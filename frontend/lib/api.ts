/**
 * API 调用封装
 */
export interface AppConfig {
    demo_mode: boolean;
    storage_backend: string;
    max_upload_mb?: number;
}

const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8001";

async function readError(response: Response, fallback: string): Promise<string> {
    try {
        const data = await response.json();
        if (typeof data?.detail === "string") return data.detail;
    } catch {
        // ignore json parse errors
    }
    return fallback;
}

/**
 * 获取后端运行配置（演示/真实模式、存储方式）
 */
export async function getConfig(): Promise<AppConfig> {
    const response = await fetch(`${API_BASE}/api/v1/config`);
    if (!response.ok) {
        throw new Error("获取配置失败");
    }
    return response.json();
}

/**
 * 获取 OSS 预签名上传 URL
 */
export async function getOssPresignUrl(filename: string): Promise<{ uploadUrl: string; accessUrl: string; contentType: string }> {
    const response = await fetch(`${API_BASE}/api/v1/oss/presign?filename=${encodeURIComponent(filename)}`);
    if (!response.ok) {
        throw new Error(await readError(response, "获取上传 URL 失败"));
    }
    const data = await response.json();
    return {
        uploadUrl: data.uploadUrl.trim().replace(/^["']|["']$/g, ''),
        accessUrl: data.accessUrl.trim().replace(/^["']|["']$/g, ''),
        contentType: data.contentType
    };
}

/**
 * 上传图片到 OSS
 */
export async function uploadImageToOss(file: File): Promise<string> {
    // 生成文件名
    const ext = file.name.split(".").pop() || "jpg";
    const filename = `${Date.now()}.${ext}`;

    // 获取预签名 URL
    const { uploadUrl, accessUrl, contentType } = await getOssPresignUrl(filename);

    // 上传图片
    const response = await fetch(uploadUrl, {
        method: "PUT",
        body: file,
        headers: {
            "Content-Type": contentType,
        },
    });

    if (!response.ok) {
        throw new Error(`图片上传失败: ${response.status}`);
    }

    // 返回可访问的图片路径
    return accessUrl;
}

/**
 * 统一图片上传入口：按后端配置选择本地存储或 OSS
 */
export async function uploadImage(file: File): Promise<string> {
    const cfg = await getConfig();

    if (cfg.storage_backend === "oss") {
        return uploadImageToOss(file);
    }

    const form = new FormData();
    form.append("file", file);

    const response = await fetch(`${API_BASE}/api/v1/files/upload`, {
        method: "POST",
        body: form,
    });

    if (!response.ok) {
        throw new Error(await readError(response, "图片上传失败"));
    }

    const data = await response.json();
    const url: string = data.url;
    return url.startsWith("http") ? url : `${API_BASE}${url}`;
}

/**
 * 流式聊天
 */
export async function streamChat(
    message: string,
    onChunk: (chunk: string) => void,
    image_url?: string,
    onError?: (error: Error) => void,
    onComplete?: () => void,
    threadId?: string,
    signal?: AbortSignal
): Promise<void> {
    try {
        const response = await fetch(`${API_BASE}/api/v1/chat/stream`, {
            method: "POST",
            body: JSON.stringify({
                message,
                image_url: image_url,
                thread_id: threadId,
            }),
            headers: {
                "Content-Type": "application/json",
            },
            signal,
        });

        if (!response.ok) {
            throw new Error(await readError(response, "请求失败"));
        }

        const reader = response.body?.getReader();
        if (!reader) {
            throw new Error("无法读取响应流");
        }

        const decoder = new TextDecoder();

        while (true) {
            const {done, value} = await reader.read();
            if (done) {
                onComplete?.();
                break;
            }

            const chunk = decoder.decode(value, {stream: true});
            onChunk(chunk);
        }
    } catch (error) {
        onError?.(error as Error);
    }
}

/**
 * 获取聊天历史
 */
export async function getChatHistory(threadId: string): Promise<{ role: string; content: unknown }[]> {
    const response = await fetch(`${API_BASE}/api/v1/chat/messages?thread_id=${encodeURIComponent(threadId)}`);
    if (!response.ok) {
        throw new Error("获取历史消息失败");
    }
    const data = await response.json();
    return data.messages;
}

/**
 * 清空聊天历史
 */
export async function clearChatHistory(threadId: string): Promise<void> {
    const response = await fetch(`${API_BASE}/api/v1/chat/messages?thread_id=${encodeURIComponent(threadId)}`, {
        method: "DELETE",
    });
    if (!response.ok) {
        throw new Error("清空历史消息失败");
    }
}
