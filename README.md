# AI 私厨（AI Personal Chef）

> 上传冰箱/厨房食材照片或输入食材清单，多模态 Agent 识别食材、联网检索食谱，并按营养与难度评分，流式输出带参考图的推荐报告。
>
> **一条完整闭环**：食材图片/清单输入 → 服务端校验与限流 → 多模态识别 → 联网检索（Tavily / 免 Key Bing 备选）→ 结构化食谱报告 → 流式渲染 → 多轮会话记忆 → 历史恢复/清空；没有 API Key 时自动降级为可完整演示的 Demo 回放。

[![▶ 观看 1 分钟演示视频](screenshots/demo-poster.jpg)](https://renmengjie99-cell.github.io/ai-personal-chef/)

▶ **在线播放**：[演示视频播放页](https://renmengjie99-cell.github.io/ai-personal-chef/)（点击封面直接播放 · 约 58 秒 · 真实模式实录 · 模型等待时间已剪掉，流式输出局部加速） · [GIF 预览](screenshots/demo.gif)

`Python 3.11+` · `FastAPI` · `LangChain` · `Qwen3.5-Plus` · `Tavily / Bing` · `SQLite` · `Next.js` · `MIT`

---

## 架构总览

![AI 私厨 · 全栈架构与前后端交互时序图](docs/architecture-diagram.png)

> 高清原图：[PNG](docs/architecture-diagram.png) · [可编辑 SVG](docs/architecture-diagram.svg)（2560×1520，可直接导入 Figma / draw.io 二次编辑）

---

## 项目闭环

```mermaid
flowchart LR
    subgraph FE["前端 Next.js 控制台"]
        A["上传食材图 / 输入食材清单"]
        B["流式渲染报告<br/>多轮追问 / 刷新恢复"]
    end

    subgraph BE["FastAPI 后端（闭环核心）"]
        C["接入层<br/>参数校验 · CORS · 按 IP 限流"]
        M{"运行模式<br/>DEMO_MODE"}
        U["文件服务<br/>本地上传 / OSS 预签名"]
        IMG["图片入模转换<br/>/uploads → base64 data URL"]
        AG["LangChain create_agent<br/>系统提示词 + 工具调用"]
        T["web_search 工具<br/>Tavily / 免 Key Bing 备选"]
        LLM["Qwen3.5-Plus 多模态模型"]
        F["流式输出治理<br/>Markdown 图片过滤"]
        CP[("SqliteSaver<br/>personal_chief.db")]
        DM["Demo 回放<br/>fixtures.json"]
        DD[("SQLite<br/>demo_history.db")]
    end

    A --> C --> M
    M -->|"真实模式"| U --> IMG --> AG
    AG --> LLM
    AG --> T
    AG --> CP
    AG --> F --> B
    M -->|"DEMO_MODE=1 或无 Key"| DM
    DM --> DD --> F
    B -->|"下一轮 message + image_url + thread_id"| C
```

| 闭环环节 | 发生了什么 | 关键实现 |
| :--- | :--- | :--- |
| **1. 输入** | 上传食材照片或直接输入食材清单，前端带上 `thread_id` 发起对话 | `files.py` 本地存储 / `oss.py` 预签名；`GET /api/v1/config` 驱动前端选择上传方式 |
| **2. 理解** | 多模态模型识别照片中的可见食材，结合清单整理“当前可用食材” | `personal_chief.py` 中 `get_agent()` + 系统提示词；本地图片自动转 base64 data URL 送入模型 |
| **3. 检索** | Agent 调用 `web_search` 工具检索食谱网页与参考图 | `SEARCH_PROVIDER=auto/tavily/bing`；`web_search.py` 抓取 Bing 网页 + 图片并校验直链可用性 |
| **4. 生成与输出** | 模型按营养、难度评分排序，流式输出带参考图的 Markdown 报告 | `agent.stream(..., stream_mode="messages")` + `MarkdownImageFilter` + `StreamingResponse` |
| **5. 记忆** | 会话按 `thread_id` 持久化，追问能沿用上下文，刷新页面可恢复历史 | LangGraph `SqliteSaver`（`personal_chief.db`）；Demo 模式用 `demo_history.db` |
| **6. 降级与验证** | 没有 Key 自动切换 Demo；模型异常返回可读提示；评测验证整条链路 | 懒初始化 + `fixtures.json` 流式回放；`scripts/evaluate_demo.py` + 22 个后端测试 |

**闭环不只是“问一句答一句”**：

- **对话闭环**：同一 `thread_id` 的多轮消息由 `SqliteSaver` 持久化，前端刷新后通过 `GET /api/v1/chat/messages` 恢复；
- **工具闭环**：模型只负责决策，联网检索由后端工具完成；模型拿不到图片直链时，后端过滤层会把非图片 `![]()` 降级成普通链接，避免裂图；
- **降级闭环**：无 Key / 显式 `DEMO_MODE=1` 时走预置回答流式回放，上传、校验、流式、历史、清空全部可走通；
- **质量闭环**：演示模式评测脚本 + 单元测试 + 真实模式人工实测，约束接口契约和输出格式。

---

## 后端设计（核心）

后端是一个 **FastAPI + LangChain Agent + SQLite 持久化** 的有状态服务，负责鉴权前的参数校验、限流、文件存储、Agent 编排、工具调用、流式输出治理和历史管理。

### 分层与模块职责

| 层次 | 模块 | 职责与实现要点 |
| :--- | :--- | :--- |
| **接入层** | `app/main.py`、`app/api/v1/*.py` | FastAPI 路由、CORS、`/health`、`/api/v1/config`、`/uploads` 静态托管、前端静态资源与 SPA fallback；聊天/上传路由做参数校验与按 IP 限流 |
| **配置层** | `app/config.py` | 从项目根 `.env` / 环境变量加载配置；`resolve_demo_mode()` 在显式开启或缺少 `DASHSCOPE_API_KEY` 时自动进入演示模式；`STORAGE_BACKEND`、`SEARCH_PROVIDER`、`RATE_LIMIT_PER_MINUTE` 等统一管理 |
| **Agent 编排层** | `app/personal_chief.py` | `create_agent` 组装模型、系统提示词、搜索工具与 `SqliteSaver`；`get_agent()` / `get_checkpointer()` 懒初始化；真实模式同步生成器 `search_recipes()` 流式产出；`get_messages()` / `clear_messages()` 管理历史 |
| **工具层** | `app/web_search.py` | `SEARCH_PROVIDER=auto` 时有 Tavily Key 用 `TavilySearch(include_images=True)`，否则走免 Key Bing 搜索；Bing 抓取网页结果与图片候选，并发探测图片直链（https、图片扩展名、`image/*` 响应、无 Referer 可访问），返回 JSON 给 Agent |
| **存储层** | `app/demo_store.py`、LangGraph `SqliteSaver` | 真实模式会话写入 `personal_chief.db`（按 `thread_id`）；演示模式写入 `demo_history.db`；本地图片落盘 `app/uploads/<uuid>.<ext>`，可选 OSS 预签名直传 |
| **输出治理层** | `app/markdown_filter.py` | `MarkdownImageFilter` 流式清洗跨 chunk 的 Markdown 图片语法：只保留真实图片直链，普通网页地址降级为 `[标题](url)`；`sanitize_markdown_images()` 在读取历史消息时再次清洗 |
| **稳定性与安全** | `app/rate_limit.py`、`config.py`、`api/v1/chat.py`、`api/v1/files.py` | 线程安全滑动窗口限流（按 IP，分 `chat` / `upload` 作用域）；消息长度、线程 ID、图片地址协议、文件扩展名/大小服务端校验；`_image_to_model_url()` 带路径越界检查 |

### 一次真实模式请求的完整链路

```text
① 浏览器：GET /api/v1/config → 获知 demo_mode=false、storage_backend=local、max_upload_mb
② 可选上传：POST /api/v1/files/upload（multipart file）
   → 校验扩展名（jpg/jpeg/png/webp/gif）、非空、≤ MAX_UPLOAD_MB
   → 写入 app/uploads/<uuid>.<ext>，返回 /uploads/<name>
③ 发起对话：POST /api/v1/chat/stream
   body = { message, image_url, thread_id }
   → 限流 allow("chat", ...)：超限返回 429
   → 校验：thread_id 非空且 ≤128；message ≤2000 字；message 与 image_url 不能同时为空；
           image_url ≤2048 且必须 http(s):// 或 /uploads/ 开头
④ personal_chief.search_recipes()（同步生成器，Starlette 放到线程池消费，不阻塞事件循环）
   → 构造 HumanMessage：文本 + 图片（本地 /uploads/ 读取文件转 data:image/...;base64,...；
      http(s) 地址原样透传）
   → get_agent() 懒初始化：init_chat_model(qwen3.5-plus) + create_agent(tools=[web_search],
      checkpointer=SqliteSaver, system_prompt=...)
   → agent.stream(..., config={"configurable": {"thread_id": thread_id}}, stream_mode="messages")
   → Qwen 识别食材 → 决定调用 web_search 工具 → 后端执行 Tavily 或 Bing 搜索 → 返回网页与图片直链
   → 模型按“营养 + 难度”打分排序并输出 Markdown 报告
⑤ 每个 AIMessageChunk 经过 MarkdownImageFilter 清洗后 yield
⑥ StreamingResponse 以流式响应返回（Cache-Control: no-cache、X-Accel-Buffering: no）
⑦ 前端 fetch + ReadableStream 逐块解码渲染；图片带 referrerPolicy="no-referrer"
⑧ 会话消息由 SqliteSaver 按 thread_id 持久化，下一轮自动带入上下文
```

### 关键后端机制

**1）双模式运行与懒初始化**

- `resolve_demo_mode(demo_flag, api_key)`：只要显式 `DEMO_MODE=1` 或没有 `DASHSCOPE_API_KEY`，就进入演示模式；
- 模块导入时不创建模型 / 不连数据库，`get_agent()`、`get_checkpointer()` 首次调用才初始化，保证无 Key 也能启动、测试可隔离；
- 演示模式 `demo_stream()` 按输入类型选择 `fixtures.json` 片段（图片 / 追问 / 默认），以 `asyncio.sleep(0.05)` 流式回放并写入 `demo_history.db`；
- 真实模式若模型/搜索抛异常，`search_recipes()` 捕获后输出可读提示“信息检索失败，试试看手动输入食物列表？”，不向前端抛 500。

**2）多模态 Agent 与搜索工具降级**

- 系统提示词明确四步流程：识别评估食材 → 调用 `web_search` 检索 → 从营养与难度多维评分排序 → 结构化输出报告；
- 图片硬约束：`![菜名](图片直链)` 只能使用 `web_search` 返回的 `images[].url`；普通网页、PDF 等页面地址禁止写成图片；
- `SEARCH_PROVIDER`：`auto`（有 `TAVILY_API_KEY` 用 Tavily，否则 Bing）、`tavily`、`bing`；
- `web_search.py` 的 Bing 降级路径：
  - 抓取 Bing 网页结果（`title / url / content`）与图片候选（`url / page / title`）；
  - 只保留 `https` 且路径以 `.jpg/.jpeg/.png/.webp/.gif` 结尾的候选；
  - `ThreadPoolExecutor(max_workers=6)` 并发探测每张图片：返回 200 且 `Content-Type: image/*`（不带 Referer，兼容拒绝外链的图床）；
  - 任何异常都不抛出，返回空列表，让模型自行调整或使用网页链接。

**3）图片上传与模型输入**

- 默认 `STORAGE_BACKEND=local`：零配置即可上传，文件用 UUID 重命名避免路径穿越与覆盖；
- 可选 `STORAGE_BACKEND=oss`：`GET /api/v1/oss/presign?filename=` 返回预签名 PUT URL 与访问地址，前端直传 OSS；
- 云端模型访问不到 `localhost`：`_image_to_model_url()` 把 `/uploads/<name>` 读成字节并编码为 `data:<mime>;base64,...`，外部 `http(s)://` 图片保持不变；
- 路径安全：解析后的文件必须位于 `UPLOAD_DIR` 下，且 `resolve()` 后校验父目录关系。

**4）流式输出、过滤与并发**

- `StreamingResponse` 响应头 `Cache-Control: no-cache`、`X-Accel-Buffering: no`，避免中间代理缓冲；
- `MarkdownImageFilter` 处理跨 chunk 的 `![alt](url)`（包括 `!` 与 `[` 被拆开、URL 内带括号、超长挂起上限 1500 字符）：
  - 直接图片地址（`http(s)://…jpg`、`/` 路径、`data:image/`）保留为图片；
  - 其他地址降级为普通链接；
  - 流结束时 `flush()` 输出挂起内容；
- 真实模式 `search_recipes()` 刻意写成**同步生成器**，让 Starlette 在线程池消费；若写成 `async def` 内调用同步 `agent.stream()`，会阻塞事件循环，导致模型生成期间静态图片/配置请求无法响应。

**5）会话持久化与历史一致**

- 真实模式：`SqliteSaver`（`personal_chief.db`）按 `thread_id` 保存 LangGraph 消息；
- 演示模式：`demo_history.db` 的 `demo_messages(thread_id, role, content, ts)` 表；
- `GET /api/v1/chat/messages?thread_id=` 返回 `{messages: [{role, content}, ...]}`；`DELETE` 清空（真实模式 `delete_thread(thread_id)`）；
- 读取真实历史时对 `AIMessage` 内容再次执行 `sanitize_markdown_images()`，旧会话也不会出现裂图。

**6）校验、限流与安全**

- 接入层校验：`thread_id` 必填且 ≤128 字符；`message` ≤2000 字；消息与图片不能同时为空；`image_url` ≤2048 且协议白名单；
- 上传校验：只允许 `jpg/jpeg/png/webp/gif`，空文件 400，超过 `MAX_UPLOAD_MB` 返回 413；
- 限流：`app/rate_limit.py` 进程内滑动窗口（60 秒），按 IP 分 `chat` / `upload` 计数，优先读取 `CF-Connecting-IP` / `X-Forwarded-For`；超限返回 429；`RATE_LIMIT_PER_MINUTE=0` 关闭；单进程演示够用，多实例需换 Redis；
- 密钥只从环境变量 / `.env` 读取，`.env` 已加入 `.gitignore`，仓库内不含任何真实 Key。

### API 一览

| 方法 | 路径 | 说明 |
| :--- | :--- | :--- |
| `GET` | `/health` | 健康检查：`status` / `demo_mode` / `storage_backend` |
| `GET` | `/api/v1/config` | 前端配置：`demo_mode` / `storage_backend` / `max_upload_mb` |
| `POST` | `/api/v1/files/upload` | 本地上传图片（multipart，字段名 `file`），返回 `/uploads/<name>` |
| `GET` | `/api/v1/oss/presign?filename=` | 获取 OSS 预签名上传地址与访问地址（需配置 `OSS_*`） |
| `POST` | `/api/v1/chat/stream` | 流式对话，body：`message`、`image_url`、`thread_id` |
| `GET` | `/api/v1/chat/messages?thread_id=` | 查询会话历史 |
| `DELETE` | `/api/v1/chat/messages?thread_id=` | 清空会话历史 |

完整请求/响应示例与错误码见 [docs/api.md](docs/api.md)，更多设计说明见 [docs/architecture.md](docs/architecture.md)。

---

## 界面与功能特性

- **多模态食材识别**：上传食材照片，由 `qwen3.5-plus`（DashScope OpenAI-compatible 接口）识别可见食材；也可直接输入食材清单。
- **联网食谱搜索**：Tavily 或免 Key Bing 备选，返回网页结果与经校验的图片直链。
- **流式对话与多轮记忆**：后端 `StreamingResponse` + 前端 `ReadableStream`，回答逐字输出；同一 `thread_id` 自动延续上下文。
- **双存储后端**：默认本地图片上传（零配置），可切换阿里云 OSS 预签名上传。
- **演示模式**：没有 API Key 或显式开启时，用预置回答流式回放，保证页面完整可演示。
- **输出清洗与服务端校验**：流式过滤 Markdown 图片避免裂图；消息长度、线程标识、图片地址、文件类型/大小均在服务端校验。
- **美食杂志风界面**：柔粉 → 丁香紫 → 奶油色渐变底，大圆角白色卡片、胶囊输入条、食材圆图与菜品实拍图（配色与卡片语言参考 [Dribbble 设计稿](https://dribbble.com/shots/27590305-AI-Meal-Planner-Recipe-Keeper-Mobile-App-UI-Design)）。
  - 左侧封面栏：今日封面、今日备菜、示例提问；
  - 右侧对话卡片：空会话展示主厨问候与推荐卡片；回答中的 Markdown 图片渲染为带图注的圆角菜品卡片；
  - 演示图片来自 Unsplash / Wikimedia Commons，作者与授权见 [docs/image-credits.md](docs/image-credits.md)。

---

## 界面截图与演示视频

| 首页 | 带图片回答 | 多轮追问 |
| :---: | :---: | :---: |
| ![home](screenshots/01-home.png) | ![answer](screenshots/02-image-answer.png) | ![followup](screenshots/03-followup.png) |

真实模式（上传冰箱照片 → 识别食材 → 检索带图食谱，需配置百炼 Key）：

![real mode](screenshots/04-real-mode.png)

### 演示视频

- 在线播放（GitHub Pages）：<https://renmengjie99-cell.github.io/ai-personal-chef/>（GitHub 文件页对较大的二进制文件不提供预览，所以用 Pages 播放页承载 HTML5 播放器）
- 文件：`screenshots/demo.mp4`（1440×900，H.264 High / yuv420p，30fps，约 58 秒，约 5MB），封面图 `screenshots/demo-poster.jpg`
- 内容：美食杂志风界面 → 上传冰箱照片并提问 → 真实模式（`qwen3.5-plus` 识图 + Bing 联网检索 + 流式带图报告）→ 新建会话 → 文本提问「我有鸡蛋和番茄」→ 带图食谱 → 结尾页
- 为控制时长：两轮真实模型等待（约 13s / 12s）已剪掉，只保留短暂「思考中」画面，流式输出按 1.25× 加速，画面顶部有中文字幕说明

---

## 快速开始

### 方式一：Docker 一键演示（无需 API Key）

```bash
docker compose up --build
# 打开 http://localhost:8001
```

默认 `DEMO_MODE=1`、`STORAGE_BACKEND=local`，页面右上角显示“演示模式”，可以点击“使用示例图片”体验完整流程。

### 方式二：真实模式（Docker）

```bash
cp .env.example .env
# 编辑 .env：填写 DASHSCOPE_API_KEY、TAVILY_API_KEY（或 SEARCH_PROVIDER=bing）；
# 如使用 OSS 再填写 OSS_*，并把 STORAGE_BACKEND 改为 oss
docker compose up --build
```

`DEMO_MODE=0` 且配置了 `DASHSCOPE_API_KEY` 时走真实模型与联网搜索。Tavily 没有可用额度时可以设 `SEARCH_PROVIDER=bing`，改用免 Key 的 Bing 网页/图片搜索；本地图片上传会自动转 base64 发给模型，无需额外配置 OSS。公网部署建议同时设置 `RATE_LIMIT_PER_MINUTE=10`。

### 方式三：本地开发

```bash
# 后端
cd backend
pip install -r requirements.txt
python -m app.main          # http://localhost:8001

# 前端（另开终端）
cd frontend
npm install
npm run dev                 # http://localhost:3000
```

前端开发模式下默认请求 `http://localhost:8001`；可通过 `NEXT_PUBLIC_API_BASE` 修改。Docker 构建时前端导出为静态文件，由 FastAPI 在后端同源托管（单端口 `8001`）。

### 环境变量

| 变量 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `DASHSCOPE_API_KEY` | 空 | 通义千问/DashScope Key；为空时自动进入演示模式 |
| `DASHSCOPE_BASE_URL` | `https://dashscope.aliyuncs.com/compatible-mode/v1` | OpenAI-compatible 端点 |
| `LLM_MODEL` | `qwen3.5-plus` | 多模态模型名 |
| `TAVILY_API_KEY` | 空 | Tavily 搜索 Key（配额用尽时可改用 `SEARCH_PROVIDER=bing`） |
| `SEARCH_PROVIDER` | `auto` | 搜索工具：`auto`（有 Tavily Key 用 Tavily，否则用 Bing）、`tavily`、`bing` |
| `DEMO_MODE` | `0` | 设为 `1` 强制演示模式；无模型 Key 时自动演示 |
| `STORAGE_BACKEND` | `local` | `local` 或 `oss` |
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:8001` | 允许的跨域来源 |
| `MAX_UPLOAD_MB` | `5` | 图片上传大小上限 |
| `RATE_LIMIT_PER_MINUTE` | `0` | 按 IP 的每分钟对话/上传请求上限；`0` 为关闭，公网演示建议设 `10` |
| `OSS_*` | 空 | 使用 OSS 时填写 `OSS_ACCESS_KEY_ID` / `OSS_ACCESS_KEY_SECRET` / `OSS_BUCKET` 等 |
| `LANGSMITH_*` | 空 | 可选：LangSmith 追踪 |

---

## 测试与验证

```bash
cd backend
pytest -q
```

| 检查项 | 结果 |
| :--- | :--- |
| 后端单元测试（配置、Markdown 过滤、上传、聊天接口、真实模式辅助与限流） | 22 passed |
| 前端静态构建（Next.js 16） | 通过 |
| 演示模式评测（10 条：7 文本 + 3 图片） | 流式完成率 10/10，结构完整率 10/10，图片链接有效率 13/13，平均耗时 0.29s |
| 演示模式 UI 流程（无 Key：示例图片 → 流式回答 → 追问） | 通过（见上方截图） |
| 真实模式（`qwen3.5-plus` 识图 + Bing 搜索 + 本地图片上传） | 已实测：上传冰箱照片 → 识别食材 → 3 道带参考图食谱，单次约 30–45s（需自备百炼 Key） |

演示模式评测脚本：`scripts/evaluate_demo.py`，完整明细见 [docs/evaluation.md](docs/evaluation.md)。
该评测用于验证接口链路、流式输出、Demo 回放与图片链接格式，不代表真实大模型回答质量。

---

## 项目结构

```text
ai-personal-chef/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI 入口、CORS、路由挂载、/uploads 与静态前端托管
│   │   ├── config.py            # 环境变量、运行模式、限流/上传/存储配置
│   │   ├── personal_chief.py    # create_agent、懒初始化、流式对话、历史读写、本地图转 base64
│   │   ├── web_search.py        # 免 Key Bing 网页/图片搜索工具（Tavily 备选）
│   │   ├── markdown_filter.py   # 流式与历史 Markdown 图片清洗
│   │   ├── rate_limit.py        # 按 IP 的滑动窗口限流
│   │   ├── demo_store.py        # 演示模式 SQLite 会话历史
│   │   ├── demo/fixtures.json   # 演示回答片段
│   │   ├── api/v1/chat.py       # 对话 / 历史 / 清空（校验 + 限流 + StreamingResponse）
│   │   ├── api/v1/files.py      # 本地图片上传（扩展名 / 大小 / UUID 重命名）
│   │   ├── api/v1/oss.py        # OSS 预签名上传（可选）
│   │   └── models/schemas.py    # Pydantic 请求模型
│   ├── tests/                   # pytest（22 条）
│   ├── requirements.txt
│   └── pytest.ini
├── frontend/
│   ├── app/page.tsx             # 杂志风首页：封面栏、对话卡片、模式徽标
│   ├── components/              # Welcome / ChatInput / ChatMessage / RecipeCard
│   ├── lib/api.ts               # 配置、上传、流式聊天、历史接口封装
│   ├── lib/showcase.ts          # 首页食材与今日推荐展示数据
│   └── public/
│       ├── images/              # 菜品与食材演示图（来源见 docs/image-credits.md）
│       └── sample-fridge.png    # 示例食材图片
├── docs/                        # 架构、API、演示脚本、评测、图片授权
├── screenshots/                 # 截图、demo.gif、demo.mp4 与视频封面
├── Dockerfile                   # 多阶段构建：Next.js 静态导出 → FastAPI 同源托管
├── docker-compose.yml
├── .env.example
├── .dockerignore
└── LICENSE
```

---

## 设计取舍与已知局限

- **演示模式用预置回答**：保证无 Key 也能演示 UI 与交互；真实效果需配置 DashScope。搜索可通过 `SEARCH_PROVIDER=bing` 使用免 Key Bing 兜底，但稳定性和结果质量不如 Tavily。
- **本地图片上传 vs OSS**：本地存储让陌生人零配置运行；真实模式下后端会把 `/uploads/` 图片转成 base64 data URL 发给模型，所以不配 OSS 也能识图。`STORAGE_BACKEND=oss` 仍作为可选方案保留，适合大图或需要公网图片地址的场景。
- **SQLite 会话存储**：单机演示够用；多用户/生产应换 Postgres 等持久化方案并增加鉴权。
- **缺少完整账号体系**：已有按 IP 限流与参数校验，但没有登录、用户隔离与配额计费；公网部署前应补充。
- **限流为进程内内存实现**：单进程有效，多实例部署需换成 Redis 等共享限流。
- **模型名与端点可配置**：通过 `LLM_MODEL` 与 `DASHSCOPE_BASE_URL` 可切换其他 OpenAI-compatible 多模态模型。

---

## Roadmap

- [ ] 增加多轮食谱追问的结构化卡片渲染
- [ ] 增加会话列表侧栏与历史切换
- [ ] 增加真实模式的评测报告（Demo 模式评测见 [docs/evaluation.md](docs/evaluation.md)）
- [ ] 增加可选登录/鉴权与分布式限流（Redis）
- [ ] 支持更多图片存储后端

---

## 图片与授权

演示界面使用的菜品与食材照片来自 Unsplash（Unsplash License）与 Wikimedia Commons（Public Domain），完整作者、来源链接与授权说明见 [docs/image-credits.md](docs/image-credits.md)。

---

## License

[MIT](LICENSE)
