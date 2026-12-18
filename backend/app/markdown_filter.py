"""Markdown image filtering helpers.

The model sometimes puts ordinary web page links inside Markdown image syntax
(``![alt](https://example.com/page)``), which renders as a broken image.  These
helpers keep direct image URLs intact and turn other links into normal links.
The streaming filter also handles Markdown syntax split across chunks.
"""
from __future__ import annotations

import re

_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".avif")


def _is_direct_image_url(url: str) -> bool:
    """Return True if the URL can be loaded as an image by a browser."""
    u = (url or "").strip().strip("<>")
    if not u:
        return False
    low = u.lower()
    if low.startswith("data:image/"):
        return True
    if low.startswith(("http://", "https://", "/")):
        # 去掉查询参数再判断扩展名，例如 xxx.jpg?imageView2/...
        path = low.split("?", 1)[0].split("#", 1)[0]
        return path.endswith(_IMAGE_EXTS)
    return False


def _find_url_end(text: str, start: int) -> int:
    """找与 ( 配对的 )，兼容 URL 本身带括号的情况。"""
    depth = 0
    for i in range(start, min(len(text), start + 1000)):
        ch = text[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            if depth == 0:
                return i
            depth -= 1
        elif ch == "\n":
            return -1
    return -1


class MarkdownImageFilter:
    """流式过滤 Markdown 图片，跨 chunk 也能完整识别 ![alt](url)。"""

    MAX_PENDING = 1500

    def __init__(self) -> None:
        self._pending = ""

    def feed(self, text: str) -> str:
        self._pending += text
        out: list[str] = []
        while True:
            start = self._pending.find("![")
            if start == -1:
                # 结尾单独一个 "!" 先留到下一块，防止 "!" 和 "[" 被拆开
                if self._pending.endswith("!"):
                    out.append(self._pending[:-1])
                    self._pending = "!"
                else:
                    out.append(self._pending)
                    self._pending = ""
                break

            out.append(self._pending[:start])
            rest = self._pending[start:]
            close = rest.find("](", 2)
            end = _find_url_end(rest, close + 2) if close != -1 else -1
            if end == -1:
                if len(rest) > self.MAX_PENDING:
                    out.append(rest)
                    self._pending = ""
                else:
                    self._pending = rest
                break

            alt = rest[2:close]
            url = rest[close + 2:end].strip()
            if _is_direct_image_url(url):
                out.append(rest[:end + 1])
            else:
                out.append(f"[{alt}]({url})")
            self._pending = rest[end + 1:]
        return "".join(out)

    def flush(self) -> str:
        text, self._pending = self._pending, ""
        return text


_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)\n]+)\)")


def _image_to_link(match: re.Match) -> str:
    """非图片直链转成普通链接，用于历史消息。"""
    if _is_direct_image_url(match.group(2)):
        return match.group(0)
    return f"[{match.group(1)}]({match.group(2)})"


def sanitize_markdown_images(text: str) -> str:
    """把历史消息里的非图片 ![]() 链接转成普通链接。"""
    if not isinstance(text, str):
        return text
    return _IMAGE_RE.sub(_image_to_link, text)
