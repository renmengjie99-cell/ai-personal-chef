# AI 私厨（AI Personal Chef）

> 上传冰箱/厨房食材照片或输入食材清单，多模态 Agent 识别食材、联网搜索食谱，并按营养与难度给出带参考图的推荐报告。

[![▶ 观看 1 分钟演示视频](screenshots/demo-poster.jpg)](https://renmengjie99-cell.github.io/ai-personal-chef/)

▶ **在线播放**：[演示视频播放页](https://renmengjie99-cell.github.io/ai-personal-chef/)（点击封面直接播放 · 约 58 秒 · 真实模式实录 · 模型等待时间已剪掉，流式输出局部加速） · [GIF 预览](screenshots/demo.gif)

`Python 3.11+` · `FastAPI` · `LangChain` · `Next.js` · `SQLite` · `MIT`

---

## 功能特性

- **多模态食材识别**：支持上传食材图片，由 `qwen3.5-plus`（DashScope OpenAI-compatible 接口）识别可见食材。
- **联网食谱搜索**：支持 Tavily 搜索；没有可用 Tavily Key 时可切换免 Key 的 Bing 搜索（`SEARCH_PROVIDER=bing`），同时返回网页结果与经校验的图片直链。
- **本地图片直传模型**：真实模式下，`/uploads/` 本地图片在发给模型前自动转为 base64 data URL，不配 OSS 也能让 `qwen3.5-plus` 真正识图。
- **公网演示限流**：`RATE_LIMIT_PER_MINUTE` 按 IP 限制对话与上传频率，配合消息/文件大小校验，降低公开演示时的额度滥用风险。
- **流式对话**：后端 `StreamingResponse` + 前端 `ReadableStream`，回答逐字输出。
- **多轮会话记忆**：LangGraph `SqliteSaver` + `thread_id` 持久化历史，支持历史查询与清空。
- **双存储后端**：默认本地图片上传（零配置），可切换阿里云 OSS 预签名上传。
- **演示模式**：没有 API Key 或显式开启时，用预置回答流式回放，保证页面完整可演示。
- **输出清洗**：流式过滤 Markdown 图片，避免模型把普通网页写进 `![]()` 导致裂图。
- **服务端校验**：消息长度、线程标识、图片地址、文件类型/大小均在服务端校验。
- **美食杂志风界面**：柔粉 → 丁香紫 → 奶油色渐变底，大圆角白色卡片、胶囊输入条、食材圆图与菜品实拍图。

### 界面风格

前端参考 [AI Meal Planner & Recipe Keeper Mobile App UI Design](https://dribbble.com/shots/27590305-AI-Meal-Planner-Recipe-Keeper-Mobile-App-UI-Design) 的配色与卡片语言，做成“美食杂志”风格：

- **左侧封面栏**：今日封面（番茄炒蛋主菜图）、今日备菜（番茄 / 鸡蛋 / 青椒 / 香葱圆图）、试试这样问（三条示例提问）。
- **右侧对话卡片**：空会话时展示主厨问候、示例图片入口和“今日推荐”三张小卡片；回答中的 Markdown 图片会自动渲染成带图注的圆角菜品卡片。
- **配色**：取色自参考稿的 `#EEE5EB` 丁香紫、`#CDD150` 青柠绿、`#165DE8` 钴蓝、`#976344` 暖棕、`#150F08` 墨色。
- **演示图片**：主菜与食材图来自 Unsplash / Wikimedia Commons，作者与授权见 [docs/image-credits.md](docs/image-credits.md)。

---

## 架构

```mermaid
flowchart LR
    Browser["Next.js 前端<br/>聊天 / 图片上传 / 流式渲染"] -->|"REST / 流式响应"| API["FastAPI 后端"]
    API --> Chat["聊天接口<br/>参数校验"]
    Chat -->|"DEMO_MODE=1"| Demo["Demo 回放<br/>fixtures.json"]
    Chat -->|"真实模式"| Agent["LangChain create_agent"]
    Agent --> LLM["Qwen3.5-Plus<br/>DashScope"]
    Agent --> Tavily["Tavily Search"]
    Agent --> CP[("SqliteSaver<br/>会话历史")]
    API --> Files["图片上传<br/>本地存储 / OSS"]
    Files --> Upload[("uploads / OSS")]
```

数据流：

1. 前端上传图片（本地 `/api/v1/files/upload` 或 OSS 预签名）；
2. 前端向 `/api/v1/chat/stream` 发送文本 + 图片地址 + `thread_id`；
3. 后端按运行模式选择 Demo 回放或真实 Agent；
4. 真实模式：Agent 识别图片 → 调用 Tavily → 生成带参考图的食谱报告 → 流式返回；
5. 历史消息按 `thread_id` 存入 SQLite，页面刷新可恢复。

更多设计说明见 [docs/architecture.md](docs/architecture.md)。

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
# 编辑 .env，填写 DASHSCOPE_API_KEY、TAVILY_API_KEY；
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

前端开发模式下默认请求 `http://localhost:8001`；可通过 `NEXT_PUBLIC_API_BASE` 修改。

### 环境变量

| 变量 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `DASHSCOPE_API_KEY` | 空 | 通义千问/DashScope Key；为空时自动进入演示模式 |
| `DASHSCOPE_BASE_URL` | `https://dashscope.aliyuncs.com/compatible-mode/v1` | OpenAI-compatible 端点 |
| `LLM_MODEL` | `qwen3.5-plus` | 多模态模型名 |
| `TAVILY_API_KEY` | 空 | Tavily 搜索 Key（配额用尽时可改用 `SEARCH_PROVIDER=bing`） |
| `SEARCH_PROVIDER` | `auto` | 搜索工具：`auto`（有 Tavily Key 用 Tavily，否则用 Bing）、`tavily`、`bing` |
| `DEMO_MODE` | `0` | 设为 `1` 强制演示模式 |
| `STORAGE_BACKEND` | `local` | `local` 或 `oss` |
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:8001` | 允许的跨域来源 |
| `MAX_UPLOAD_MB` | `5` | 图片上传大小上限 |
| `RATE_LIMIT_PER_MINUTE` | `0` | 按 IP 的每分钟对话/上传请求上限；`0` 为关闭，公网演示建议设 `10` |
| `OSS_*` | 空 | 使用 OSS 时填写 `OSS_ACCESS_KEY_ID` / `OSS_ACCESS_KEY_SECRET` / `OSS_BUCKET` 等 |
| `LANGSMITH_*` | 空 | 可选：LangSmith 追踪 |

---

## 界面截图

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

## API

| 方法 | 路径 | 说明 |
| :--- | :--- | :--- |
| `GET` | `/health` | 健康检查，返回运行模式与存储方式 |
| `GET` | `/api/v1/config` | 前端配置：`demo_mode`、`storage_backend`、`max_upload_mb` |
| `POST` | `/api/v1/files/upload` | 本地上传图片（multipart，字段名 `file`） |
| `GET` | `/api/v1/oss/presign?filename=` | 获取 OSS 预签名上传地址（可选） |
| `POST` | `/api/v1/chat/stream` | 流式对话，body：`message`、`image_url`、`thread_id` |
| `GET` | `/api/v1/chat/messages?thread_id=` | 查询会话历史 |
| `DELETE` | `/api/v1/chat/messages?thread_id=` | 清空会话历史 |

详细请求/响应示例见 [docs/api.md](docs/api.md)。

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
│   │   ├── main.py              # FastAPI 入口、CORS、静态前端、/uploads
│   │   ├── config.py            # 环境变量与运行模式
│   │   ├── personal_chief.py    # Agent、懒初始化、Demo 流、历史、本地图转 base64
│   │   ├── web_search.py        # 免 Key 的 Bing 网页/图片搜索工具（Tavily 备选）
│   │   ├── rate_limit.py        # 按 IP 的滑动窗口限流
│   │   ├── markdown_filter.py   # 流式 Markdown 图片清洗
│   │   ├── demo_store.py        # 演示模式会话历史
│   │   ├── demo/fixtures.json   # 演示回答片段
│   │   ├── api/v1/chat.py       # 对话 / 历史 / 清空
│   │   ├── api/v1/files.py      # 本地图片上传
│   │   └── api/v1/oss.py        # OSS 预签名（可选）
│   ├── tests/                   # pytest
│   ├── requirements.txt
│   └── pytest.ini
├── frontend/
│   ├── app/page.tsx             # 杂志风首页：封面栏、对话卡片、模式徽标
│   ├── components/              # Welcome / ChatInput / ChatMessage / RecipeCard
│   ├── lib/api.ts               # 配置、上传、流式聊天封装
│   ├── lib/showcase.ts          # 首页食材与今日推荐展示数据
│   └── public/
│       ├── images/              # 菜品与食材演示图（来源见 docs/image-credits.md）
│       └── sample-fridge.png    # 示例食材图片
├── docs/                        # 架构、API、演示脚本、评测、图片授权
├── screenshots/                 # 截图、demo.gif、demo.mp4 与视频封面
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── .dockerignore
└── LICENSE
```

---

## 设计取舍与已知局限

- **演示模式用预置回答**：保证无 Key 也能演示 UI 与交互；真实效果需配置 DashScope 与 Tavily。
- **本地图片上传 vs OSS**：本地存储让陌生人零配置运行；真实模式下后端会把 `/uploads/` 图片转成 base64 data URL 发给模型，所以不配 OSS 也能识图。`STORAGE_BACKEND=oss` 仍作为可选方案保留，适合大图或需要公网图片地址的场景。
- **SQLite 会话存储**：适合单机演示；多用户/生产应换 Postgres 等持久化方案并增加鉴权。
- **单用户演示**：没有登录、限流、配额控制；公网部署前应补充。
- **模型名与端点可配置**：通过 `LLM_MODEL` 与 `DASHSCOPE_BASE_URL` 可切换其他 OpenAI-compatible 多模态模型。

---

## Roadmap

- [ ] 增加多轮食谱追问的结构化卡片渲染
- [ ] 增加会话列表侧栏与历史切换
- [ ] 增加真实模式的评测报告（Demo 模式评测见 [docs/evaluation.md](docs/evaluation.md)）
- [ ] 增加可选登录与限流
- [ ] 支持更多图片存储后端

---

## 图片与授权

演示界面使用的菜品与食材照片来自 Unsplash（Unsplash License）与 Wikimedia Commons（Public Domain），完整作者、来源链接与授权说明见 [docs/image-credits.md](docs/image-credits.md)。

---

## License

[MIT](LICENSE)
