import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI 私厨 · AI 私人厨师",
  description: "上传食材图片或输入食材清单，AI 私厨帮你识别食材、联网找食谱，并给出带参考图的推荐报告。",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN">
      <body className="antialiased">
        {children}
      </body>
    </html>
  );
}
