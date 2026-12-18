# API 说明

默认地址：`http://localhost:8001`。生产/演示模式由后端配置决定。

## GET /health

```json
{
  "status": "ok",
  "demo_mode": true,
  "storage_backend": "local"
}
```

## GET /api/v1/config

```json
{
  "demo_mode": true,
  "storage_backend": "local",
  "max_upload_mb": 5
}
```

## POST /api/v1/files/upload

- `Content-Type: multipart/form-data`
- 字段：`file`
- 允许：`jpg / jpeg / png / webp / gif`
- 默认上限：5MB

成功响应：

```json
{
  "url": "/uploads/2a98f7b0b53d40d4a4b4cf644c82b60a.png",
  "filename": "2a98f7b0b53d40d4a4b4cf644c82b60a.png",
  "size": 12345
}
```

错误：`400` 扩展名/空文件/存储后端不匹配；`413` 超过大小限制；`429` 超过 `RATE_LIMIT_PER_MINUTE` 限流时返回「请求过于频繁，请稍后再试」。

## GET /api/v1/oss/presign?filename=xxx.png

仅在 `STORAGE_BACKEND=oss` 且配置了 `OSS_BUCKET` 等变量时使用；未配置返回 `503`。

成功响应：

```json
{
  "uploadUrl": "https://...",
  "contentType": "image/png",
  "accessUrl": "https://<bucket>.<endpoint>/xxx.png"
}
```

## POST /api/v1/chat/stream

请求体：

```json
{
  "message": "帮我看看能做什么",
  "image_url": "/uploads/xxx.png",
  "thread_id": "thread-1"
}
```

约束：

- `message` 最长 2000 字，与 `image_url` 不能同时为空；
- `thread_id` 必填，最长 128；
- `image_url` 可为空，且只接受 `http://`、`https://`、`/uploads/` 开头。

响应：`text/event-stream` 原始文本流（逐段输出）；前端使用 `ReadableStream` 逐块拼接。真实模式下 `image_url` 为 `/uploads/...` 时，后端会读取对应文件转成 base64 data URL 发给模型，不要求图片公网可达。超过 `RATE_LIMIT_PER_MINUTE` 限流时返回 `429`。

## GET /api/v1/chat/messages?thread_id=thread-1

```json
{
  "messages": [
    {"role": "user", "content": "帮我看看能做什么"},
    {"role": "assistant", "content": "（演示模式）..."}
  ]
}
```

## DELETE /api/v1/chat/messages?thread_id=thread-1

```json
{"success": true}
```
