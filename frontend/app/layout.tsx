import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI 私人厨师",
  description: "上传食材图片，获取个性化食谱推荐",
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
