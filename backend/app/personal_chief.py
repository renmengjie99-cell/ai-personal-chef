from __future__ import annotations

import asyncio
import base64
import json
import mimetypes
import sqlite3
from pathlib import Path

from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage
from langchain_core.tools import tool
from langchain_tavily import TavilySearch
from langgraph.checkpoint.sqlite import SqliteSaver

from app import config
from app.common.logger import logger
from app.markdown_filter import MarkdownImageFilter, sanitize_markdown_images
from app.web_search import bing_search

# 1. Agent 系统提示词
system_prompt = """
你是一名私人厨师。收到用户提供的食材照片或清单后，请按以下流程操作：
1.识别和评估食材：若用户提供照片，首先辨识所有可见食材。基于食材的外观状态，评估其新鲜度与可用量，整理出一份“当前可用食材清单”。
2.智能食谱检索：优先调用 web_search 工具，以“可用食材清单”为核心关键词，查找可行菜谱。
3.多维度评估与排序：从营养价值和制作难度两个维度对检索到的候选食谱进行量化打分，并根据得分排序，制作简单且营养丰富的排名靠前。
4.结构化方案输出：把排序后的食谱整理为一份结构清晰的建议报告，要包含食谱信息、得分、推荐理由、食谱的参考图片，帮助用户快速做出决策。

参考图片的硬性要求：
- 图片地址只能取 web_search 返回的 images 列表里的 url 字段（已经是可直接访问的图片直链，通常以 .jpg/.jpeg/.png/.webp/.gif 结尾），用 ![菜名](图片直链) 展示。
- 普通网页、PDF、Facebook、Cookpad、下厨房等页面地址都不是图片，严禁写进 ![]()，否则页面会显示裂图。
- 拿不到图片直链时，改为输出 [查看食谱页面](网页链接)，或者干脆不写参考图，绝对不要编造图片地址。
- web_search 返回的 results 是网页搜索结果（title/url/content），images 是图片结果（url/page/title）；引用网页时用 [标题](url) 的普通链接格式。

请严格按照流程，优先调用 web_search 工具搜索食谱，搜索不到的情况下才能自己发挥。
"""

# 2. 懒初始化：没有 Key 时也能导入模块并运行演示模式
_agent = None
_checkpointer = None
_connection = None
_fixtures = None

FIXTURE_PATH = Path(__file__).resolve().parent / "demo" / "fixtures.json"


def get_checkpointer() -> SqliteSaver:
    global _checkpointer, _connection
    if _checkpointer is None:
        config.DB_DIR.mkdir(parents=True, exist_ok=True)
        _connection = sqlite3.connect(
            str(config.DB_DIR / "personal_chief.db"),
            check_same_thread=False,
        )
        _checkpointer = SqliteSaver(_connection)
        _checkpointer.setup()
    return _checkpointer


@tool
def web_search(query: str) -> str:
    """联网搜索食谱网页和参考图片。

    query 填中文搜索词（如“番茄炒蛋 做法”）。返回 JSON 文本：
    results 为网页结果（title/url/content），images 为可直接引用的图片直链（url/page/title）。
    """
    return json.dumps(bing_search(query), ensure_ascii=False)


def _build_search_tool():
    """按配置选择搜索工具：Tavily 或免 Key 的 Bing 搜索。"""
    provider = config.SEARCH_PROVIDER
    if provider == "auto":
        provider = "tavily" if config.TAVILY_API_KEY else "bing"
    if provider == "tavily" and config.TAVILY_API_KEY:
        return TavilySearch(
            max_results=5,
            topic="general",
            # 让搜索结果带上图片直链，否则模型手里没有图片
            include_images=True,
            include_image_descriptions=True,
        )
    return web_search


def get_agent():
    global _agent
    if _agent is None:
        if not config.DASHSCOPE_API_KEY:
            raise RuntimeError("DASHSCOPE_API_KEY 未配置，无法启动真实模型")

        model = init_chat_model(
            model=config.LLM_MODEL,
            model_provider="openai",
            base_url=config.DASHSCOPE_BASE_URL,
            api_key=config.DASHSCOPE_API_KEY,
        )
        _agent = create_agent(
            model=model,
            tools=[_build_search_tool()],
            checkpointer=get_checkpointer(),
            system_prompt=system_prompt,
        )
    return _agent


def _load_fixtures() -> dict:
    global _fixtures
    if _fixtures is None:
        _fixtures = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    return _fixtures


async def demo_stream(prompt: str, image: str, thread_id: str):
    """演示模式：按预置片段流式回放，并写入演示历史库。"""
    from app import demo_store

    demo_store.add(thread_id, "user", prompt or ("[图片]" if image else ""))

    fixtures = _load_fixtures()
    if image:
        key = "image"
    elif any(word in (prompt or "") for word in ("详细", "做法", "怎么做")):
        key = "followup"
    else:
        key = "default"

    chunks = fixtures.get(key) or fixtures.get("default") or ["（演示模式）"]
    full = ""
    for chunk in chunks:
        await asyncio.sleep(0.05)
        full += chunk
        yield chunk

    demo_store.add(thread_id, "assistant", full)


def _image_to_model_url(image: str) -> str:
    """把本地 /uploads/ 图片转成 data URL，云端多模态模型才能读取。

    上传接口返回的是相对地址 `/uploads/<name>`，DashScope 无法访问 localhost；
    这里在发给模型前把文件内容编码成 base64 data URL。http(s) 地址原样返回。
    """
    image = (image or "").strip()
    if not image.startswith("/uploads/"):
        return image
    name = Path(image.split("?", 1)[0].split("#", 1)[0]).name
    upload_root = config.UPLOAD_DIR.resolve()
    path = (upload_root / name).resolve()
    if upload_root not in path.parents or not path.is_file():
        return image
    mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{data}"


# 3. 流式对话
# 注意：这里刻意写成同步生成器（def + yield），Starlette 会把同步迭代器放到线程池里消费，
# 不会阻塞事件循环；若写成 async def，内部的同步 agent.stream() 会卡住整个服务，
# 导致模型生成期间静态图片/配置请求都无法响应。
def search_recipes(prompt: str, image: str, thread_id: str):
    """调用 agent 搜索食谱（真实模式）。"""
    logger.info(f"[用户]: {prompt}, image: {image}, thread_id: {thread_id}")
    try:
        # 判断是否有图片，封装不同格式的消息
        if not image or image.strip() == "":
            message = HumanMessage(content=prompt)
        else:
            message = HumanMessage(content=[
                {"type": "image", "url": _image_to_model_url(image)},
                {"type": "text", "text": prompt},
            ])

        agent = get_agent()

        # 流式调用 Agent
        image_filter = MarkdownImageFilter()
        for chunk, metadata in agent.stream(
            {"messages": [message]},
            {"configurable": {"thread_id": thread_id}},
            stream_mode="messages",
        ):
            if isinstance(chunk, AIMessageChunk) and chunk.content:
                content = chunk.content
                if not isinstance(content, str):
                    content = "".join(
                        part.get("text", "") for part in content if isinstance(part, dict)
                    )
                text = image_filter.feed(content)
                if text:
                    yield text

        tail = image_filter.flush()
        if tail:
            yield tail

    except Exception as e:
        logger.error(f"\n[错误]: {str(e)}")
        yield "信息检索失败，试试看手动输入食物列表？"


# 4. 清空会话
def clear_messages(thread_id: str):
    """清空会话"""
    logger.info(f"清空历史消息，thread_id: {thread_id}")
    if config.DEMO_MODE:
        from app import demo_store
        demo_store.clear(thread_id)
    else:
        get_checkpointer().delete_thread(thread_id)


# 5. 查询会话历史
def get_messages(thread_id: str) -> list[dict]:
    """获取会话历史"""
    logger.info(f"获取历史消息，thread_id: {thread_id}")

    if config.DEMO_MODE:
        from app import demo_store
        return demo_store.get(thread_id)

    # 根据 thread_id 查询 checkpoint
    checkpoint = get_checkpointer().get({"configurable": {"thread_id": thread_id}})

    # 如果不存在，返回空列表
    if not checkpoint:
        return []

    # 安全获取 messages
    channel_values = checkpoint.get("channel_values")
    if not channel_values:
        return []

    messages = channel_values.get("messages", [])
    if not messages:
        return []

    # 转换消息格式
    result = []
    for msg in messages:
        if not msg.content:
            continue

        if isinstance(msg, HumanMessage):
            result.append({"role": "user", "content": msg.content})
        elif isinstance(msg, AIMessage):
            content = msg.content
            # 历史消息同样清洗，旧会话里的裂图重新打开也不会再显示破图图标
            if isinstance(content, str):
                content = sanitize_markdown_images(content)
            result.append({"role": "assistant", "content": content})

    return result
