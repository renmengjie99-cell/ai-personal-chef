/**
 * 聊天消息组件（美食杂志风）
 */
import {Message} from "@/types/chat";
import {User, Loader2, ChefHat} from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

interface ChatMessageProps {
    message: Message;
}

export function ChatMessage({message}: ChatMessageProps) {
    const isUser = message.role === "user";
    const streaming = message.loading || message.streaming;

    if (isUser) {
        return (
            <div className="flex justify-end animate-fade-in">
                <div className="flex max-w-[88%] flex-row-reverse items-end gap-2.5">
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white text-ink shadow-sm ring-1 ring-black/5">
                        <User size={15}/>
                    </div>
                    <div className="rounded-[24px] rounded-br-[8px] bg-blue px-4 py-3 text-[14px] leading-relaxed text-white shadow-[0_14px_28px_-16px_rgba(22,93,232,0.9)]">
                        {message.imageUrl && (
                            <img
                                src={message.imageUrl}
                                alt="上传的食材图片"
                                className="mb-2 max-h-48 w-auto max-w-[220px] rounded-[16px] object-cover ring-2 ring-white/30"
                            />
                        )}
                        <p className="whitespace-pre-wrap">
                            {typeof message.content === "string" ? message.content : JSON.stringify(message.content)}
                        </p>
                    </div>
                </div>
            </div>
        );
    }

    return (
        <div className="flex justify-start animate-fade-in">
            <div className="flex min-w-0 max-w-[94%] items-start gap-2.5">
                <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-ink text-lime shadow-[0_10px_18px_-10px_rgba(21,15,8,0.8)]">
                    {streaming ? (
                        <Loader2 size={15} className="animate-spin"/>
                    ) : (
                        <ChefHat size={15}/>
                    )}
                </div>
                <div className="min-w-0 rounded-[24px] rounded-tl-[8px] bg-white/95 px-4 py-3.5 text-[14px] leading-relaxed text-ink-soft shadow-[0_18px_40px_-28px_rgba(21,15,8,0.5)] ring-1 ring-white md:px-5">
                    <div className="mb-1.5 flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.18em] text-muted">
                        <span className="h-1.5 w-1.5 rounded-full bg-lime"/>
                        AI 私厨 · 食谱建议
                    </div>
                    <div className="max-w-none [&>*:first-child]:mt-0">
                        <ReactMarkdown
                            remarkPlugins={[remarkGfm]}
                            components={{
                                h1: ({children}) => <h1 className="mb-1.5 mt-3 text-lg font-bold text-ink">{children}</h1>,
                                h2: ({children}) => <h2 className="mb-1.5 mt-3 text-base font-bold text-ink">{children}</h2>,
                                h3: ({children}) => <h3 className="mb-1 mt-2.5 text-[15px] font-semibold text-ink">{children}</h3>,
                                h4: ({children}) => <h4 className="mb-1 mt-2.5 text-[14px] font-semibold text-ink">{children}</h4>,
                                p: ({children}) => <p className="mb-2.5 leading-[1.75] last:mb-0">{children}</p>,
                                ul: ({children}) => <ul className="mb-2.5 list-disc space-y-1 pl-5 marker:text-brown">{children}</ul>,
                                ol: ({children}) => <ol className="mb-2.5 list-decimal space-y-1.5 pl-5 marker:font-semibold marker:text-brown">{children}</ol>,
                                li: ({children}) => <li className="leading-relaxed [&_ol]:mt-1 [&_ol]:mb-0 [&_ul]:mb-0 [&_ul]:mt-1 [&_ul]:space-y-0.5">{children}</li>,
                                a: ({href, children}) => (
                                    <a href={href} className="font-medium text-blue underline decoration-blue/30 underline-offset-2 hover:decoration-blue" target="_blank" rel="noopener noreferrer">
                                        {children}
                                    </a>
                                ),
                                strong: ({children}) => <strong className="font-semibold text-ink">{children}</strong>,
                                em: ({children}) => <em className="italic text-ink-soft">{children}</em>,
                                code: ({children}) => <code className="rounded-md bg-[#f3ece4] px-1.5 py-0.5 font-mono text-[12.5px] text-brown">{children}</code>,
                                pre: ({children}) => <pre className="mb-2.5 overflow-x-auto rounded-[16px] bg-ink p-3.5 text-[12.5px] text-paper">{children}</pre>,
                                blockquote: ({children}) => (
                                    <blockquote className="my-3 rounded-[18px] border-l-4 border-lime bg-[#f7f1e7] px-4 py-3 text-[12.5px] leading-relaxed text-ink-soft [&_p]:mb-0">
                                        {children}
                                    </blockquote>
                                ),
                                table: ({children}) => <table className="mb-3 w-full border-collapse text-[13px]">{children}</table>,
                                thead: ({children}) => <thead className="bg-[#f7f1e7]">{children}</thead>,
                                tbody: ({children}) => <tbody>{children}</tbody>,
                                tr: ({children}) => <tr className="border-b border-black/5">{children}</tr>,
                                th: ({children}) => <th className="border-b border-black/5 px-2.5 py-2 text-left font-semibold text-ink">{children}</th>,
                                td: ({children}) => <td className="border-b border-black/5 px-2.5 py-2">{children}</td>,
                                img: ({src, alt}) => (
                                    <span className="my-3 block overflow-hidden rounded-[20px] bg-[#f5efe6] shadow-[0_18px_36px_-22px_rgba(21,15,8,0.5)] ring-1 ring-black/5">
                                        {typeof src === "string" && src ? (
                                            <img
                                                src={src}
                                                alt={alt ?? "参考图片"}
                                                className="aspect-[16/10] max-h-[300px] w-full object-cover"
                                                loading="lazy"
                                                referrerPolicy="no-referrer"
                                            />
                                        ) : null}
                                        {alt ? (
                                            <span className="flex items-center gap-1.5 px-3.5 py-2 text-[11px] font-medium text-ink-soft">
                                                <span className="h-1.5 w-1.5 rounded-full bg-lime"/>{alt}
                                            </span>
                                        ) : null}
                                    </span>
                                ),
                            }}
                        >
                            {String(message.content || "")}
                        </ReactMarkdown>
                        {streaming && String(message.content || "").length === 0 && (
                            <span className="inline-flex items-center gap-1 pt-1">
                                <span className="typing-dot h-1.5 w-1.5 rounded-full bg-brown"/>
                                <span className="typing-dot h-1.5 w-1.5 rounded-full bg-brown" style={{animationDelay: "0.15s"}}/>
                                <span className="typing-dot h-1.5 w-1.5 rounded-full bg-brown" style={{animationDelay: "0.3s"}}/>
                            </span>
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
}
