"use client";

import {useState, useEffect, useRef} from "react";
import {Message} from "@/types/chat";
import {ChatMessage} from "@/components/ChatMessage";
import {ChatInput} from "@/components/ChatInput";
import {Welcome} from "@/components/Welcome";
import {
    clearChatHistory,
    getChatHistory,
    getConfig,
    streamChat,
    uploadImage,
} from "@/lib/api";
import type {AppConfig} from "@/lib/api";
import {generateUUID} from "@/lib/utils";
import {INGREDIENTS} from "@/lib/showcase";
import {
    ChefHat,
    Plus,
    ArrowUpRight,
    Clock,
    Star,
    Flame,
    Leaf,
    MessageCircle,
} from "lucide-react";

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
        <div className="relative flex min-h-screen flex-col lg:h-screen lg:overflow-hidden">
            {/* 背景：柔粉 → 丁香紫 → 奶油色的杂志封面底色 */}
            <div className="pointer-events-none fixed inset-0 -z-10 bg-[linear-gradient(120deg,#f7e3ee_0%,#eee5eb_26%,#f4eff6_52%,#f8eee2_78%,#f6e2d2_100%)]"/>
            <div className="pointer-events-none fixed inset-0 -z-10 opacity-75">
                <div className="absolute -left-24 -top-24 h-96 w-96 rounded-full bg-[#f6c9df] blur-3xl"/>
                <div className="absolute right-[-7rem] top-1/3 h-[28rem] w-[28rem] rounded-full bg-[#f8dfc4] blur-3xl"/>
                <div className="absolute bottom-[-9rem] left-1/3 h-96 w-96 rounded-full bg-[#d9e2fa] opacity-70 blur-3xl"/>
                <div className="absolute left-1/2 top-8 h-56 w-56 rounded-full bg-lime/25 blur-3xl"/>
            </div>

            {/* 顶部栏 */}
            <header className="relative z-20 mx-auto flex w-full max-w-[1360px] items-center justify-between gap-3 px-4 pb-3 pt-4 md:px-6 md:pt-5">
                <div className="flex min-w-0 items-center gap-3">
                    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-[16px] bg-ink shadow-[0_10px_24px_-10px_rgba(21,15,8,0.6)]">
                        <ChefHat size={22} className="text-lime" strokeWidth={2.2}/>
                    </div>
                    <div className="min-w-0">
                        <div className="flex items-center gap-2">
                            <h1 className="text-[20px] font-bold leading-none tracking-tight text-ink">AI 私厨</h1>
                            <span className="hidden rounded-full bg-white/70 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.18em] text-ink-soft ring-1 ring-white sm:inline-block">
                                AI Personal Chef
                            </span>
                        </div>
                        <p className="mt-1 hidden truncate text-[11px] tracking-[0.08em] text-muted sm:block">
                            AI 私人厨师 · 把冰箱变成一本美食杂志
                        </p>
                    </div>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                    {config && (
                        <span className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-medium ring-1 backdrop-blur ${
                            config.demo_mode
                                ? "bg-butter/80 text-[#6a4c00] ring-[#e8cf7a]/60"
                                : "bg-mint text-[#1e5b49] ring-[#9fd3c2]/60"
                        }`}>
                            <span className={`h-1.5 w-1.5 rounded-full ${
                                config.demo_mode ? "bg-[#c79a17]" : "bg-[#2e8b6e]"
                            }`}/>
                            {config.demo_mode ? "演示模式" : "真实模式"}
                        </span>
                    )}
                    <button
                        type="button"
                        onClick={handleNewChat}
                        disabled={processing}
                        className="inline-flex items-center gap-1.5 rounded-full bg-ink px-4 py-2.5 text-sm font-medium text-paper shadow-[0_10px_24px_-12px_rgba(21,15,8,0.8)] transition-all hover:bg-[#2b2116] active:scale-95 disabled:cursor-not-allowed disabled:opacity-40"
                    >
                        <Plus size={16} strokeWidth={2.4}/>
                        <span>新建会话</span>
                    </button>
                </div>
            </header>

            {/* 主内容：左侧杂志封面栏 + 右侧对话卡片 */}
            <main className="relative z-10 mx-auto grid min-h-0 w-full max-w-[1360px] flex-1 grid-cols-1 gap-4 px-4 pb-4 md:px-6 md:pb-5 lg:grid-cols-[372px_minmax(0,1fr)] lg:grid-rows-[minmax(0,1fr)] lg:gap-5 lg:overflow-hidden">
                {/* 左侧栏 */}
                <aside className="soft-scroll hidden min-h-0 flex-col gap-4 lg:flex lg:overflow-y-auto lg:pr-1">
                    {/* 今日封面 */}
                    <section className="relative shrink-0 overflow-hidden rounded-[32px] bg-[linear-gradient(155deg,#f5e6f1_0%,#e9dff6_42%,#f8ebdd_100%)] p-4 shadow-[0_24px_50px_-30px_rgba(21,15,8,0.45)] ring-1 ring-white/70">
                        <div className="pointer-events-none absolute -right-10 -top-12 h-36 w-36 rounded-full bg-lime/30 blur-2xl"/>
                        <div className="pointer-events-none absolute -bottom-14 -left-10 h-36 w-36 rounded-full bg-[#f6c9df]/60 blur-2xl"/>
                        <div className="relative flex items-center justify-between">
                            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/70 px-3 py-1 text-[10px] font-semibold uppercase tracking-[0.2em] text-ink-soft backdrop-blur">
                                今日封面 · Cover
                            </span>
                            <span className="inline-flex items-center gap-1 rounded-full bg-white/85 px-2.5 py-1 text-xs font-semibold text-ink shadow-sm">
                                <Star size={12} className="fill-[#cdd150] text-[#cdd150]"/>
                                4.6
                            </span>
                        </div>
                        <div className="relative mt-3 flex items-end justify-between gap-2">
                            <div className="min-w-0">
                                <h2 className="font-display text-[27px] leading-none text-ink">番茄炒蛋</h2>
                                <p className="mt-1.5 truncate text-[12px] text-ink-soft">家常经典 · 酸甜开胃 · 10 分钟上桌</p>
                            </div>
                            <span className="mb-0.5 inline-flex shrink-0 items-center gap-1 rounded-full bg-white/75 px-2.5 py-1 text-[10.5px] font-medium text-ink-soft backdrop-blur">
                                <Leaf size={11} className="text-[#7a8b1e]"/>
                                营养均衡
                            </span>
                        </div>
                        <div className="relative mt-3">
                            <img
                                src="/images/dish-tomato-egg.jpg"
                                alt="番茄炒蛋"
                                className="h-[140px] w-full rounded-[24px] object-cover shadow-[0_16px_30px_-18px_rgba(21,15,8,0.55)]"
                            />
                            <span className="absolute left-3 top-3 inline-flex items-center gap-1 rounded-full bg-paper/90 px-2.5 py-1 text-[10.5px] font-semibold text-ink shadow-sm backdrop-blur">
                                <Flame size={11} className="text-[#c8552c]"/>
                                优质蛋白
                            </span>
                            <span className="absolute bottom-3 right-3 inline-flex items-center gap-1 rounded-full bg-lime px-2.5 py-1 text-[10.5px] font-semibold text-ink shadow-sm">
                                <Clock size={11}/>
                                10 min
                            </span>
                        </div>
                        <div className="relative mt-3 flex items-center justify-between px-0.5">
                            <div className="flex items-center gap-1.5">
                                <span className="h-1.5 w-5 rounded-full bg-ink"/>
                                <span className="h-1.5 w-1.5 rounded-full bg-ink/20"/>
                                <span className="h-1.5 w-1.5 rounded-full bg-ink/20"/>
                            </div>
                            <span className="text-[10.5px] font-medium tracking-wide text-ink-soft">
                                本期主厨推荐 · Chef&apos;s Pick
                            </span>
                        </div>
                    </section>

                    {/* 今日备菜 */}
                    <section className="shrink-0 rounded-[28px] bg-white/75 p-4 shadow-[0_18px_40px_-30px_rgba(21,15,8,0.4)] ring-1 ring-white/80 backdrop-blur-xl">
                        <div className="flex items-baseline justify-between px-1">
                            <h3 className="text-sm font-semibold text-ink">今日备菜</h3>
                            <span className="text-[11px] text-muted">4 样食材 · 冰箱实拍</span>
                        </div>
                        <div className="mt-3 flex items-start justify-between gap-1 px-0.5">
                            {INGREDIENTS.map((ing) => (
                                <div key={ing.name} className="flex w-[72px] flex-col items-center gap-1.5">
                                    <div className={`h-[52px] w-[52px] rounded-full p-[3px] ring-1 ring-white shadow-[0_10px_18px_-10px_rgba(21,15,8,0.4)] ${ing.tint}`}>
                                        <img
                                            src={ing.src}
                                            alt={ing.name}
                                            className="h-full w-full rounded-full object-cover"
                                        />
                                    </div>
                                    <span className="text-[12px] font-medium text-ink-soft">{ing.name}</span>
                                </div>
                            ))}
                        </div>
                    </section>

                    {/* 示例提问 */}
                    <section className="shrink-0 rounded-[28px] bg-white/75 p-4 shadow-[0_18px_40px_-30px_rgba(21,15,8,0.4)] ring-1 ring-white/80 backdrop-blur-xl">
                        <div className="flex items-center justify-between px-1">
                            <h3 className="text-sm font-semibold text-ink">试试这样问</h3>
                            <MessageCircle size={14} className="text-muted"/>
                        </div>
                        <div className="mt-2.5 flex flex-col gap-1.5">
                            {SAMPLE_PROMPTS.map((prompt, index) => (
                                <button
                                    key={prompt}
                                    type="button"
                                    onClick={() => handleSend(prompt)}
                                    disabled={processing}
                                    className="group flex items-center justify-between gap-2 rounded-[16px] bg-[#f7f1e7] px-3 py-2 text-left text-[12.5px] font-medium text-ink-soft transition-all hover:bg-lime/60 hover:text-ink active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-50"
                                >
                                    <span className="flex items-center gap-2">
                                        <span className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[10px] font-bold text-ink ${
                                            ["bg-blush", "bg-sky", "bg-butter"][index]
                                        }`}>
                                            {index + 1}
                                        </span>
                                        {prompt}
                                    </span>
                                    <ArrowUpRight size={14} className="shrink-0 text-muted transition-colors group-hover:text-ink"/>
                                </button>
                            ))}
                        </div>
                        <p className="mt-2.5 px-1 text-[10.5px] leading-relaxed text-muted">
                            也可以上传食材照片，或在下方直接输入你手头的食材。
                        </p>
                    </section>

                    <p className="shrink-0 px-1 pb-0.5 text-center text-[10px] text-muted">
                        演示图片来自 Unsplash 与 Wikimedia Commons
                    </p>
                </aside>

                {/* 右侧对话卡片 */}
                <section className="relative flex h-[calc(100dvh-92px)] min-h-[540px] min-w-0 flex-col overflow-hidden rounded-[30px] bg-white/65 shadow-[0_30px_70px_-40px_rgba(21,15,8,0.55)] ring-1 ring-white/80 backdrop-blur-xl md:rounded-[34px] lg:h-auto lg:min-h-0">
                    {/* 卡片顶栏 */}
                    <div className="flex items-center justify-between gap-2 border-b border-black/[0.05] px-5 pb-3 pt-5 md:px-7 md:pt-6">
                        <div className="flex items-center gap-2">
                            <span className="relative flex h-2 w-2">
                                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-lime opacity-60"/>
                                <span className="relative inline-flex h-2 w-2 rounded-full bg-[#b8bd3c]"/>
                            </span>
                            <span className="text-[13px] font-semibold tracking-wide text-ink">厨房对话</span>
                            <span className="text-[11px] text-muted">Kitchen Chat</span>
                        </div>
                        <div className="hidden items-center gap-1.5 sm:flex">
                            {["食材识别", "食谱推荐", "营养搭配"].map((tag, index) => (
                                <span
                                    key={tag}
                                    className={`rounded-full px-2.5 py-1 text-[11px] font-medium text-ink-soft ${
                                        ["bg-blush/80", "bg-sky/80", "bg-mint/80"][index]
                                    }`}
                                >
                                    {tag}
                                </span>
                            ))}
                        </div>
                    </div>

                    {/* 消息区 / 欢迎页 */}
                    <div className={`soft-scroll min-h-0 flex-1 overflow-y-auto px-4 py-4 md:px-7 md:py-5 ${messages.length === 0 ? "flex flex-col" : ""}`}>
                        {messages.length === 0 ? (
                            <Welcome onSample={handleUseSampleImage} processing={processing}/>
                        ) : (
                            <div className="mx-auto w-full max-w-3xl space-y-5">
                                {messages.map((message) => (
                                    <ChatMessage key={message.id} message={message}/>
                                ))}
                                <div ref={messagesEndRef}/>
                            </div>
                        )}
                    </div>

                    {/* 底部输入条 */}
                    <div className="px-3 pb-3 pt-1 md:px-5 md:pb-5">
                        <ChatInput onSend={handleSend} disabled={processing}/>
                    </div>
                </section>
            </main>
        </div>
    );
}
