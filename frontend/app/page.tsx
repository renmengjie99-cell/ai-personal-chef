"use client";

import {useState, useEffect, useRef} from "react";
import {Message} from "@/types/chat";
import {ChatMessage} from "@/components/ChatMessage";
import {ChatInput} from "@/components/ChatInput";
import {
    clearChatHistory,
    getChatHistory,
    getConfig,
    streamChat,
    uploadImage,
} from "@/lib/api";
import type {AppConfig} from "@/lib/api";
import {generateUUID} from "@/lib/utils";
import {UtensilsCrossed, ChefHat, Plus, ImagePlus} from "lucide-react";

const SAMPLE_IMAGE_URL = "/sample-fridge.png";
const SAMPLE_PROMPTS = [
    "帮我看看能做什么",
    "推荐一道简单的菜",
    "我有鸡蛋和番茄",
];

export default function Home() {
    const [messages, setMessages] = useState<Message[]>([]);
    const [processing, setProcessing] = useState(false);
    const [threadId, setThreadId] = useState<string>("");
    const [config, setConfig] = useState<AppConfig | null>(null);
    const messagesEndRef = useRef<HTMLDivElement>(null);
    const messageIdCounter = useRef(0);

    // 加载历史消息
    const loadHistory = async (id: string) => {
        try {
            const history = await getChatHistory(id);
            if (history && history.length > 0) {
                const loadedMessages: Message[] = history.map((msg, index) => {
                    // 处理多模态消息
                    let content = "";
                    let imageUrl: string | undefined;

                    if (typeof msg.content === 'string') {
                        content = msg.content;
                    } else if (Array.isArray(msg.content)) {
                        // 提取文本和图片
                        const parts = msg.content as { type: string; text?: string; url?: string }[];
                        for (const part of parts) {
                            if (part.type === 'text' && part.text) {
                                content += part.text;
                            } else if (part.type === 'image' && part.url) {
                                imageUrl = part.url;
                            }
                        }
                    }

                    return {
                        id: `history_${index}_${Date.now()}`,
                        role: msg.role as "user" | "assistant",
                        content,
                        imageUrl,
                        timestamp: Date.now() - (history.length - index) * 1000,
                    };
                });
                setMessages(loadedMessages);
                messageIdCounter.current = loadedMessages.length;
            }
        } catch (error) {
            console.error("加载历史消息失败:", error);
        }
    };

    // 页面加载时从 localStorage 读取或生成 thread_id 并加载历史
    useEffect(() => {
        // 从 localStorage 获取 thread_id，不存在则生成新的
        let storedThreadId = localStorage.getItem("thread_id");
        if (!storedThreadId) {
            storedThreadId = generateUUID();
            localStorage.setItem("thread_id", storedThreadId);
        }
        setThreadId(storedThreadId);
        loadHistory(storedThreadId);

        getConfig()
            .then((cfg) => setConfig(cfg))
            .catch((error) => console.error("获取配置失败:", error));
    }, []);

    // 新建会话
    const handleNewChat = async () => {
        if (processing) return;
        // 清空当前会话历史
        if (threadId) {
            try {
                await clearChatHistory(threadId);
            } catch (error) {
                console.error("清空历史失败:", error);
            }
        }
        // 生成新 thread_id 并保存到 localStorage
        const newThreadId = generateUUID();
        localStorage.setItem("thread_id", newThreadId);
        setThreadId(newThreadId);
        // 清空消息
        setMessages([]);
        messageIdCounter.current = 0;
    };

    // 滚动到底部
    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({behavior: "smooth"});
    }, [messages]);

    // 添加消息
    const addMessage = (message: Omit<Message, "id" | "timestamp">) => {
        messageIdCounter.current += 1;
        const newMessage: Message = {
            ...message,
            id: `msg_${messageIdCounter.current}_${Date.now()}`,
            timestamp: Date.now(),
        };
        setMessages((prev) => [...prev, newMessage]);
        return newMessage;
    };

    // 处理发送消息
    const handleSend = async (text: string, file?: File) => {
        if (processing) return;

        let imageUrl: string | undefined;

        // 如果有图片，按后端存储配置上传（local 或 OSS）
        if (file) {
            try {
                imageUrl = await uploadImage(file);
            } catch (error) {
                console.error("图片上传失败:", error);
                addMessage({
                    role: "assistant",
                    content: "图片上传失败，请稍后重试。",
                });
                return;
            }
        }

        // 添加用户消息
        addMessage({
            role: "user",
            content: text || "上传了一张食材图片",
            imageUrl,
        });

        setProcessing(true);

        // 添加助手消息（流式输出）
        const assistantMessageId = addMessage({
            role: "assistant",
            content: "",
            streaming: true,
        }).id;

        try {
            await streamChat(
                text || "这是我冰箱里的食物，帮我看看能做什么佳肴？",
                (chunk) => {
                    // 更新消息内容
                    setMessages((prev) =>
                        prev.map((msg) =>
                            msg.id === assistantMessageId
                                ? {...msg, content: msg.content + chunk}
                                : msg
                        )
                    );
                }, imageUrl,
                (error) => {
                    console.error("聊天失败:", error);
                    setMessages((prev) =>
                        prev.map((msg) =>
                            msg.id === assistantMessageId
                                ? {
                                    ...msg,
                                    content: msg.content + `\n[错误]: ${error.message}`,
                                    streaming: false,
                                }
                                : msg
                        )
                    );
                },
                () => {
                    // 流式输出完成
                    setMessages((prev) =>
                        prev.map((msg) =>
                            msg.id === assistantMessageId
                                ? {...msg, streaming: false}
                                : msg
                        )
                    );
                },
                threadId
            );
        } finally {
            setProcessing(false);
        }
    };

    // 使用内置示例图片发起一次演示
    const handleUseSampleImage = async () => {
        if (processing) return;
        try {
            const response = await fetch(SAMPLE_IMAGE_URL);
            if (!response.ok) {
                throw new Error("示例图片加载失败");
            }
            const blob = await response.blob();
            const file = new File([blob], "sample-fridge.png", {type: "image/png"});
            await handleSend("帮我看看能做什么", file);
        } catch (error) {
            console.error("示例图片发送失败:", error);
            addMessage({
                role: "assistant",
                content: "示例图片加载失败，请稍后重试或手动上传图片。",
            });
        }
    };

    return (
        <div className="min-h-screen relative">
            {/* 背景 */}
            <div className="fixed inset-0 bg-gradient-to-br from-amber-50 via-orange-50 to-red-50"/>
            <div className="fixed inset-0 opacity-30">
                <div className="absolute top-20 left-10 w-72 h-72 bg-orange-200 rounded-full mix-blend-multiply filter blur-xl animate-pulse"/>
                <div className="absolute top-40 right-10 w-96 h-96 bg-amber-200 rounded-full mix-blend-multiply filter blur-xl animate-pulse" style={{animationDelay: '1s'}}/>
                <div className="absolute bottom-20 left-1/3 w-80 h-80 bg-red-100 rounded-full mix-blend-multiply filter blur-xl animate-pulse" style={{animationDelay: '2s'}}/>
            </div>

            {/* 固定顶部标题栏 */}
            <header className="fixed top-0 left-0 right-0 z-50 p-4">
                <div className="max-w-4xl mx-auto bg-white/80 backdrop-blur-sm rounded-2xl shadow-lg border border-white/50 px-6 py-4 flex items-center justify-between gap-3">
                    <div className="flex items-center gap-3">
                        <div className="p-2 bg-gradient-to-br from-orange-500 to-red-500 rounded-xl">
                            <ChefHat className="text-white" size={24}/>
                        </div>
                        <div>
                            <div className="flex items-center gap-2">
                                <h1 className="text-xl font-bold bg-gradient-to-r from-orange-600 to-red-600 bg-clip-text text-transparent">AI 私人厨师</h1>
                                {config && (
                                    <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ${
                                        config.demo_mode
                                            ? "bg-amber-100 text-amber-700"
                                            : "bg-green-100 text-green-700"
                                    }`}>
                                        <span className={`w-1.5 h-1.5 rounded-full ${
                                            config.demo_mode ? "bg-amber-500" : "bg-green-500"
                                        }`}/>
                                        {config.demo_mode ? "演示模式" : "真实模式"}
                                    </span>
                                )}
                            </div>
                            <p className="text-sm text-gray-500">上传食材图片，获取个性化食谱推荐</p>
                        </div>
                    </div>
                    <button
                        onClick={handleNewChat}
                        disabled={processing}
                        className="flex items-center gap-2 px-4 py-2 bg-orange-500 hover:bg-orange-600 disabled:bg-orange-300 text-white rounded-xl transition-colors shrink-0"
                    >
                        <Plus size={18}/>
                        <span>新建会话</span>
                    </button>
                </div>
            </header>

            {/* 主内容区域 */}
            <div className="relative flex flex-col min-h-screen max-w-4xl mx-auto px-4 pt-24 pb-24">
                {/* 聊天区域 */}
                <div className="flex-1 bg-white/60 backdrop-blur-sm rounded-2xl shadow-lg border border-white/50 overflow-hidden flex flex-col">
                    <div className="flex-1 overflow-y-auto p-4">
                        {messages.length === 0 ? (
                            <div className="h-full flex flex-col items-center justify-center text-gray-400 mt-3 px-4">
                                <div className="p-4 bg-white/80 rounded-full mb-4">
                                    <UtensilsCrossed size={48} className="text-orange-400"/>
                                </div>
                                <p className="text-lg font-medium text-gray-600">上传食材图片开始吧</p>
                                <p className="text-sm mt-2 text-gray-400">我会帮您识别食材并推荐食谱</p>

                                <button
                                    onClick={handleUseSampleImage}
                                    disabled={processing}
                                    className="mt-5 flex items-center gap-2 px-4 py-2.5 bg-gradient-to-r from-orange-500 to-red-500 hover:from-orange-600 hover:to-red-600 disabled:from-gray-300 disabled:to-gray-300 text-white rounded-xl shadow-md transition-all"
                                >
                                    <ImagePlus size={18}/>
                                    <span>使用示例图片</span>
                                </button>

                                <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
                                    {SAMPLE_PROMPTS.map((prompt) => (
                                        <button
                                            key={prompt}
                                            onClick={() => handleSend(prompt)}
                                            disabled={processing}
                                            className="px-3 py-1.5 rounded-full bg-white/80 border border-orange-200 text-sm text-gray-600 hover:border-orange-400 hover:text-orange-600 disabled:opacity-50 transition-colors"
                                        >
                                            {prompt}
                                        </button>
                                    ))}
                                </div>
                            </div>
                        ) : (
                            <div className="space-y-4">
                                {messages.map((message) => (
                                    <ChatMessage key={message.id} message={message}/>
                                ))}
                                <div ref={messagesEndRef}/>
                            </div>
                        )}
                    </div>
                </div>
            </div>

            {/* 固定底部输入区域 */}
            <div className="fixed bottom-0 left-0 right-0 z-50 p-4">
                <div className="max-w-4xl mx-auto bg-white/80 backdrop-blur-sm rounded-2xl shadow-lg border border-white/50">
                    <ChatInput onSend={handleSend} disabled={processing}/>
                </div>
            </div>
        </div>
    );
}
