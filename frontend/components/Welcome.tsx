/**
 * 空会话欢迎页：主厨问候 + 示例图片入口 + 今日推荐小卡片
 */
import {ImagePlus, ArrowUpRight, Clock, Star, Sparkles} from "lucide-react";
import {TODAY_PICKS} from "@/lib/showcase";

interface WelcomeProps {
    onSample: () => void;
    processing: boolean;
}

export function Welcome({onSample, processing}: WelcomeProps) {
    return (
        <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col justify-center py-2">
            <div className="animate-fade-in">
                <div className="flex flex-wrap items-center gap-2">
                    <span className="inline-flex items-center gap-1.5 rounded-full bg-ink px-3 py-1.5 text-[11px] font-medium tracking-wide text-paper">
                        <Sparkles size={12} className="text-lime"/>
                        今日主厨灵感 · Issue 01
                    </span>
                    <span className="inline-flex items-center rounded-full bg-white/80 px-3 py-1.5 text-[11px] text-ink-soft ring-1 ring-white">
                        冰箱里有什么，就做什么
                    </span>
                </div>

                <h2 className="mt-4 text-[28px] font-bold leading-[1.18] tracking-tight text-ink md:text-[36px]">
                    把寻常食材，做成
                    <span className="whitespace-nowrap">
                        <span className="relative mx-1 inline-block font-display text-[1.08em] font-normal italic text-brown">
                            好味道
                            <span className="absolute -bottom-0.5 left-0 -z-10 h-2 w-full -rotate-1 rounded-full bg-lime/70"/>
                        </span>
                        。
                    </span>
                </h2>
                <p className="mt-2.5 max-w-xl text-[13.5px] leading-relaxed text-ink-soft md:text-[14px]">
                    上传一张冰箱或厨房的照片，或直接告诉我你有哪些食材。AI 私厨会识别食材、联网搜索菜谱，并按营养与难度给出带参考图的推荐报告。
                </p>

                <div className="mt-5 flex flex-wrap items-center gap-3">
                    <button
                        type="button"
                        onClick={onSample}
                        disabled={processing}
                        className="group inline-flex items-center gap-2 rounded-full bg-ink px-5 py-3 text-sm font-semibold text-paper shadow-[0_16px_30px_-14px_rgba(21,15,8,0.75)] transition-all hover:bg-[#2b2116] active:scale-95 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                        <ImagePlus size={17} className="text-lime"/>
                        使用示例图片
                        <ArrowUpRight size={15} className="transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5"/>
                    </button>
                    <span className="text-xs text-muted">或点击下方图片按钮，上传你的冰箱照片</span>
                </div>
            </div>

            <div className="mt-6">
                <div className="mb-2.5 flex items-baseline justify-between">
                    <h3 className="text-sm font-semibold text-ink">
                        今日推荐
                        <span className="ml-1.5 text-[11px] font-normal text-muted">Recommended for you</span>
                    </h3>
                    <span className="text-[11px] text-muted">照着点，不会错</span>
                </div>
                <div className="grid grid-cols-3 gap-2.5 md:gap-3">
                    {TODAY_PICKS.map((pick) => (
                        <div
                            key={pick.title}
                            className="rounded-[22px] bg-white/90 p-2 shadow-[0_16px_36px_-24px_rgba(21,15,8,0.45)] ring-1 ring-white md:rounded-[24px] md:p-2.5"
                        >
                            <div className={`relative h-[72px] overflow-hidden rounded-[16px] md:h-[92px] md:rounded-[18px] ${pick.bg}`}>
                                <img src={pick.img} alt={pick.title} className="h-full w-full object-cover"/>
                                <span className="absolute left-2 top-2 inline-flex items-center gap-1 rounded-full bg-white/90 px-2 py-0.5 text-[10px] font-semibold text-ink shadow-sm backdrop-blur">
                                    <Star size={10} className="fill-[#cdd150] text-[#cdd150]"/>
                                    {pick.score}
                                </span>
                            </div>
                            <div className="px-1 pb-0.5 pt-2 md:pt-2.5">
                                <p className="truncate text-[12.5px] font-semibold text-ink md:text-[13px]">{pick.title}</p>
                                <p className="mt-1 flex items-center gap-1 truncate text-[10.5px] text-muted md:text-[11px]">
                                    <Clock size={11} className="shrink-0"/>
                                    {pick.time} · {pick.level} · {pick.tag}
                                </p>
                            </div>
                        </div>
                    ))}
                </div>
            </div>
        </div>
    );
}
