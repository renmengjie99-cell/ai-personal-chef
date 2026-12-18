/**
 * 首页「美食杂志」展示数据：食材与今日推荐。
 * 所有图片均为项目内置的演示素材，来源与授权见 docs/image-credits.md。
 */
export interface IngredientItem {
    name: string;
    src: string;
    tint: string;
}

export interface PickItem {
    title: string;
    img: string;
    score: string;
    time: string;
    level: string;
    tag: string;
    bg: string;
}

export const INGREDIENTS: IngredientItem[] = [
    {name: "番茄", src: "/images/ing-tomato.jpg", tint: "bg-blush"},
    {name: "鸡蛋", src: "/images/ing-egg.jpg", tint: "bg-butter"},
    {name: "青椒", src: "/images/ing-pepper.jpg", tint: "bg-mint"},
    {name: "香葱", src: "/images/ing-scallion.jpg", tint: "bg-sky"},
];

export const TODAY_PICKS: PickItem[] = [
    {
        title: "番茄炒蛋",
        img: "/images/dish-tomato-egg.jpg",
        score: "4.6",
        time: "10 分钟",
        level: "简单",
        tag: "高蛋白",
        bg: "bg-blush",
    },
    {
        title: "青椒炒蛋",
        img: "/images/ing-pepper.jpg",
        score: "4.2",
        time: "8 分钟",
        level: "简单",
        tag: "清爽下饭",
        bg: "bg-mint",
    },
    {
        title: "番茄鸡蛋汤",
        img: "/images/dish-soup.jpg",
        score: "4.0",
        time: "15 分钟",
        level: "简单",
        tag: "暖胃少油",
        bg: "bg-butter",
    },
];
