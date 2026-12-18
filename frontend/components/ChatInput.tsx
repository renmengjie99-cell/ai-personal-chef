/**
 * 聊天输入组件（杂志风胶囊输入条）
 */
import {useState, useRef, KeyboardEvent} from "react";
import {ImagePlus, ArrowUp, X} from "lucide-react";

interface ChatInputProps {
    onSend: (text: string, file?: File) => void;
    disabled?: boolean;
}

export function ChatInput({onSend, disabled}: ChatInputProps) {
    const [text, setText] = useState("");
    const [file, setFile] = useState<File | undefined>();
    const fileInputRef = useRef<HTMLInputElement>(null);

    const handleSend = () => {
        if (text.trim() || file) {
            onSend(text.trim(), file);
            setText("");
            setFile(undefined);
            if (fileInputRef.current) {
                fileInputRef.current.value = "";
            }
        }
    };

    const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            handleSend();
        }
    };

    const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        const selectedFile = e.target.files?.[0];
        if (selectedFile && selectedFile.type.startsWith("image/")) {
            setFile(selectedFile);
        }
    };

    return (
        <div className="rounded-[28px] bg-white px-2.5 py-2 shadow-[0_18px_40px_-24px_rgba(21,15,8,0.45)] ring-1 ring-black/5">
            {file && (
                <div className="mb-2 flex items-center gap-2.5 px-1.5 pt-1">
                    <div className="relative">
                        <img
                            src={URL.createObjectURL(file)}
                            alt="预览"
                            className="h-14 w-14 rounded-[16px] object-cover ring-1 ring-black/5"
                        />
                        <button
                            type="button"
                            onClick={() => setFile(undefined)}
                            aria-label="移除图片"
                            className="absolute -right-1.5 -top-1.5 flex h-5 w-5 items-center justify-center rounded-full bg-ink text-paper shadow transition-transform hover:scale-110"
                        >
                            <X size={11}/>
                        </button>
                    </div>
                    <span className="min-w-0 flex-1 truncate text-xs text-ink-soft">{file.name}</span>
                    <span className="rounded-full bg-mint/80 px-2 py-0.5 text-[10px] font-medium text-ink-soft">已就绪</span>
                </div>
            )}
            <div className="flex items-end gap-1.5">
                <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    disabled={disabled}
                    aria-label="上传图片"
                    title="上传食材图片"
                    className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-lime/80 text-ink transition-all hover:bg-lime active:scale-95 disabled:cursor-not-allowed disabled:opacity-50"
                >
                    <ImagePlus size={19}/>
                </button>
                <input
                    type="file"
                    ref={fileInputRef}
                    onChange={handleFileChange}
                    accept="image/*"
                    className="hidden"
                    disabled={disabled}
                />
                <textarea
                    value={text}
                    onChange={(e) => setText(e.target.value)}
                    onKeyDown={handleKeyDown}
                    placeholder="说说你有哪些食材…"
                    className="max-h-28 min-h-[44px] flex-1 resize-none bg-transparent px-2 py-3 text-[14px] leading-5 text-ink placeholder:text-muted focus:outline-none"
                    rows={1}
                    disabled={disabled}
                />
                <button
                    type="button"
                    onClick={handleSend}
                    disabled={disabled || (!text.trim() && !file)}
                    aria-label="发送"
                    title="发送"
                    className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-blue text-white shadow-[0_12px_22px_-12px_rgba(22,93,232,1)] transition-all hover:bg-[#114fcb] active:scale-95 disabled:cursor-not-allowed disabled:bg-mist disabled:shadow-none"
                >
                    <ArrowUp size={19} strokeWidth={2.4}/>
                </button>
            </div>
        </div>
    );
}
