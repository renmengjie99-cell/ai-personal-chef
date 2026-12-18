# 架构说明

## 总览

```mermaid
flowchart LR
    subgraph Client["浏览器"]
        UI["Next.js 前端<br/>Welcome / ChatInput / ChatMessage"]
    end

    subgraph Server["FastAPI 后端"]
        API["main.py<br/>/health /config /uploads"]
        Chat["chat.py<br/>参数校验"]
        Files["files.py / oss.py"]
        Agent["personal_chief.py"]
        Demo["demo_store.py + fixtures.json"]
        CFG["config.py"]
    end

    subgraph External["外部服务"]
        Qwen["DashScope<br/>qwen3.5-plus"]
        Tavily["Tavily Search"]
        OSS["阿里云 OSS（可选）"]
    end

    UI -->|"POST /api/v1/chat/stream"| Chat
    UI -->|"POST /api/v1/files/upload"| Files
    UI -->|"GET /api/v1/config"| API
    Files --> OSS
    Chat -->|"DEMO_MODE=1"| Demo
    Chat -->|"DEMO_MODE=0"| Agent
    Agent --> Qwen
    Agent --> Tavily
    Agent --> DB[("SQLite<br/>personal_chief.db")]
    Demo --> DB2[("SQLite<br/>demo_history.db")]
    CFG -.-> Chat
    CFG -.-> Agent
```

## 运行模式

| 模式 | 触发条件 | 行为 |
| :--- | :--- | :--- |
| 演示模式 | `DEMO_MODE=1` 或未配置 `DASHSCOPE_API_KEY` | 不调用模型/搜索，从 `demo/fixtures.json` 流式回放，历史写入 `demo_history.db` |
| 真实模式 | 配置了 `DASHSCOPE_API_KEY` 且 `DEMO_MODE=0` | `create_agent` + Qwen 多模态 + Tavily，历史写入 `personal_chief.db`（LangGraph SqliteSaver） |

## 请求流程（真实模式）

1. 用户在前端选择图片 → `uploadImage()` 读取 `/api/v1/config`，按 `storage_backend` 选择本地上传或 OSS 预签名；
2. 前端把消息、图片地址、`thread_id` POST 到 `/api/v1/chat/stream`；
3. `chat.py` 校验参数，调用 `personal_chief.search_recipes()`；
4. `get_agent()` 懒初始化：创建 `TavilySearch`、`init_chat_model(qwen3.5-plus)`、`create_agent(checkpointer=SqliteSaver)`；
5. `agent.stream(..., stream_mode="messages")` 输出 `AIMessageChunk`；
6. `MarkdownImageFilter` 清洗流式 Markdown 图片链接后返回前端；
7. `get_messages()` / `clear_messages()` 通过同一个 `thread_id` 读写/删除 checkpointer 历史。

## 关键设计取舍

- **懒初始化**：`config.py` 在缺 Key 时不抛异常，`get_agent()` / `get_checkpointer()` 首次使用时才创建，保证 Demo 模式可启动。
- **存储后端可切换**：默认本地存储降低运行门槛；OSS 作为生产/远程模型选项保留。
- **服务端校验**：消息长度、线程 ID、图片地址协议、文件扩展名/大小都在后端校验。
- **输出清洗**：既在流式阶段过滤（`MarkdownImageFilter`），也在历史读取阶段清洗（`sanitize_markdown_images`），避免裂图。
- **测试隔离**：pytest 使用临时目录和强制演示模式，不依赖真实 Key。
