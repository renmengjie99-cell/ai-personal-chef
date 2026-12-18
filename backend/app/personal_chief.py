from langchain.chat_models import init_chat_model
from langchain_tavily import TavilySearch
from langchain.agents import create_agent
from langgraph.checkpoint.sqlite import SqliteSaver
from langchain_core.messages import HumanMessage, AIMessageChunk, AIMessage
from app.common.logger import logger
import sqlite3
import os
import re

# 1.加载环境变量
from dotenv import load_dotenv
load_dotenv()

# 2.web搜索工具，使用tavily作为web搜索工具
web_search = TavilySearch(
    max_results=5,
    topic="general",
    # 让搜索结果带上图片直链，否则模型手里没有图片，只能拿网页地址硬凑
    include_images=True,
    include_image_descriptions=True
)

# 3.多模态模型
model = init_chat_model(
    model="qwen3.5-plus",  # 模型名称，这里选择qwen3.5-plus，这是一个多模态模型，支持图片、文本、音频、视频
    model_provider="openai",
    base_url=os.getenv("DASHSCOPE_BASE_URL"),
    api_key=os.getenv("DASHSCOPE_API_KEY")
)

# 4.初始化checkpoint
# 连接sqlite（数据库固定放在 app/db 下，避免依赖启动时的工作目录）
db_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "db")
os.makedirs(db_dir, exist_ok=True)
connection = sqlite3.connect(os.path.join(db_dir, "personal_chief.db"), check_same_thread=False)
# 初始化checkpointer
checkpointer = SqliteSaver(connection)
# 自动建表
checkpointer.setup()


# 5.Agent系统提示词
system_prompt = """
你是一名私人厨师。收到用户提供的食材照片或清单后，请按以下流程操作：
1.识别和评估食材：若用户提供照片，首先辨识所有可见食材。基于食材的外观状态，评估其新鲜度与可用量，整理出一份“当前可用食材清单”。
2.智能食谱检索：优先调用 web_search 工具，以“可用食材清单”为核心关键词，查找可行菜谱。
3.多维度评估与排序：从营养价值和制作难度两个维度对检索到的候选食谱进行量化打分，并根据得分排序，制作简单且营养丰富的排名靠前。
4.结构化方案输出：把排序后的食谱整理为一份结构清晰的建议报告，要包含食谱信息、得分、推荐理由、食谱的参考图片，帮助用户快速做出决策。

参考图片的硬性要求：
- 图片地址只能取 web_search 返回的 images 列表里的直链（通常以 .jpg/.jpeg/.png/.webp/.gif 结尾），用 ![菜名](图片直链) 展示。
- 普通网页、PDF、Facebook、Cookpad、下厨房等页面地址都不是图片，严禁写进 ![]()，否则页面会显示裂图。
- 拿不到图片直链时，改为输出 [查看食谱页面](网页链接)，或者干脆不写参考图，绝对不要编造图片地址。

请严格按照流程，优先调用 web_search 工具搜索食谱，搜索不到的情况下才能自己发挥。
"""


# 5.1 输出清洗：模型偶尔仍会把网页链接塞进 ![]()，这里统一改成普通链接，避免裂图
_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".avif")


def _is_direct_image_url(url: str) -> bool:
    """判断是否是浏览器能直接当图片加载的地址。"""
    u = (url or "").strip().strip("<>")
    if not u:
        return False
    low = u.lower()
    if low.startswith("data:image/"):
        return True
    if low.startswith(("http://", "https://", "/")):
        # 去掉查询参数再判断扩展名，例如 xxx.jpg?imageView2/...
        path = low.split("?", 1)[0].split("#", 1)[0]
        return path.endswith(_IMAGE_EXTS)
    return False


def _find_url_end(text: str, start: int) -> int:
    """找与 ( 配对的 )，兼容 URL 本身带括号的情况。"""
    depth = 0
    for i in range(start, min(len(text), start + 1000)):
        ch = text[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            if depth == 0:
                return i
            depth -= 1
        elif ch == "\n":
            return -1
    return -1


class MarkdownImageFilter:
    """流式过滤 Markdown 图片，跨 chunk 也能完整识别 ![alt](url)。"""

    MAX_PENDING = 1500

    def __init__(self) -> None:
        self._pending = ""

    def feed(self, text: str) -> str:
        self._pending += text
        out: list[str] = []
        while True:
            start = self._pending.find("![")
            if start == -1:
                # 结尾单独一个 "!" 先留到下一块，防止 "!" 和 "[" 被拆开
                if self._pending.endswith("!"):
                    out.append(self._pending[:-1])
                    self._pending = "!"
                else:
                    out.append(self._pending)
                    self._pending = ""
                break

            out.append(self._pending[:start])
            rest = self._pending[start:]
            close = rest.find("](", 2)
            end = _find_url_end(rest, close + 2) if close != -1 else -1
            if end == -1:
                if len(rest) > self.MAX_PENDING:
                    out.append(rest)
                    self._pending = ""
                else:
                    self._pending = rest
                break

            alt = rest[2:close]
            url = rest[close + 2:end].strip()
            if _is_direct_image_url(url):
                out.append(rest[:end + 1])
            else:
                out.append(f"[{alt}]({url})")
            self._pending = rest[end + 1:]
        return "".join(out)

    def flush(self) -> str:
        text, self._pending = self._pending, ""
        return text


_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)\n]+)\)")


def _image_to_link(match: re.Match) -> str:
    """非图片直链转成普通链接，用于历史消息。"""
    if _is_direct_image_url(match.group(2)):
        return match.group(0)
    return f"[{match.group(1)}]({match.group(2)})"
# 6.创建代理与接口
# 流式对话
async def search_recipes(prompt: str, image: str, thread_id: str):
    """调用agent搜索食谱"""
    logger.info(f"[用户]: {prompt}, image: {image}, thread_id: {thread_id}")
    try:
        # 判断是否有图片，封装不同格式的消息
        if not image or image.strip() == "":
            message = HumanMessage(content=prompt)
        else:
            message = HumanMessage(content=[
                {"type": "image", "url": image},
                {"type": "text", "text": prompt}
            ])

        # 流式调用Agent
        image_filter = MarkdownImageFilter()
        for chunk, metadata in agent.stream(
            {"messages": [message]},
            {"configurable": {"thread_id": thread_id}},
            stream_mode="messages"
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

# 清空会话
def clear_messages(thread_id: str):
    """清空会话"""
    logger.info(f"清空历史消息，thread_id: {thread_id}")
    checkpointer.delete_thread(thread_id)

# 查询会话历史
def get_messages(thread_id: str) -> list[dict[str, str]]:
    """获取会话历史"""
    logger.info(f"获取历史消息，thread_id: {thread_id}")

    # 根据 thread_id 查询 checkpoint
    checkpoint = checkpointer.get({"configurable": {"thread_id": thread_id}})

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
                content = _IMAGE_RE.sub(_image_to_link, content)
            result.append({"role": "assistant", "content": content})

    return result


# 7.创建Agent
agent = create_agent(
    model=model,  # 模型
    tools=[web_search],  # 工具
    checkpointer=checkpointer, # 记忆管理
    system_prompt=system_prompt  # 系统提示词
)