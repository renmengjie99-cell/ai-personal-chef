"""Keyless web + image search for recipe lookup (Bing HTML results).

Used as the `web_search` tool when Tavily is not configured or `SEARCH_PROVIDER=bing`.
Returns plain dicts that are JSON-serializable for the LangChain tool output.
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

import httpx
from bs4 import BeautifulSoup

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.6",
}
_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".gif")
_TIMEOUT = 15.0


def _to_https_image_url(url: str) -> str | None:
    """Only return https direct image URLs (public https pages block mixed content)."""
    url = (url or "").strip()
    if url.startswith("http://"):
        url = "https://" + url[len("http://"):]
    low = url.lower()
    if not low.startswith("https://"):
        return None
    path = low.split("?", 1)[0].split("#", 1)[0]
    return url if path.endswith(_IMAGE_EXTS) else None


def _image_ok(client: httpx.Client, url: str) -> bool:
    """Check that the image URL really serves an image and allows hotlinking."""
    try:
        # No Referer, same as the frontend <img referrerPolicy="no-referrer">;
        # some recipe CDNs (e.g. xiachufang) reject foreign Referer headers.
        with client.stream("GET", url, headers={**_HEADERS, "Accept": "image/*,*/*;q=0.5"}, timeout=8.0) as resp:
            content_type = resp.headers.get("content-type", "").lower()
            return resp.status_code == 200 and content_type.startswith("image/")
    except Exception:
        return False


def bing_search(query: str, max_results: int = 5, max_images: int = 6) -> dict:
    """Search Bing for recipe pages and direct image URLs. Never raises."""
    query = (query or "").strip()
    if not query:
        return {"query": query, "results": [], "images": []}

    results: list[dict[str, str]] = []
    image_candidates: list[dict[str, str]] = []
    seen_images: set[str] = set()

    with httpx.Client(headers=_HEADERS, timeout=_TIMEOUT, follow_redirects=True) as client:
        try:
            resp = client.get("https://www.bing.com/search", params={"q": query, "setlang": "zh-Hans"})
            soup = BeautifulSoup(resp.text, "lxml")
            for li in soup.select("li.b_algo"):
                link = li.select_one("h2 a")
                if not link or not link.get("href"):
                    continue
                caption = li.select_one(".b_caption p") or li.select_one("p")
                results.append({
                    "title": link.get_text(" ", strip=True),
                    "url": link["href"],
                    "content": caption.get_text(" ", strip=True) if caption else "",
                })
                if len(results) >= max_results:
                    break
        except Exception:
            pass

        try:
            resp = client.get("https://www.bing.com/images/search", params={"q": query})
            soup = BeautifulSoup(resp.text, "lxml")
            for anchor in soup.select("a.iusc"):
                raw = anchor.get("m")
                if not raw:
                    continue
                try:
                    meta = json.loads(raw)
                except Exception:
                    continue
                murl = _to_https_image_url(meta.get("murl") or "")
                if not murl or murl in seen_images:
                    continue
                seen_images.add(murl)
                image_candidates.append({
                    "url": murl,
                    "page": (meta.get("purl") or "").strip(),
                    "title": (meta.get("t") or "").strip(),
                })
                if len(image_candidates) >= max_images * 3:
                    break
        except Exception:
            pass

        images: list[dict[str, str]] = []
        if image_candidates:
            sample = image_candidates[: max_images * 3]
            with ThreadPoolExecutor(max_workers=6) as pool:
                checks = list(pool.map(lambda item: _image_ok(client, item["url"]), sample))
            for item, ok in zip(sample, checks):
                if ok:
                    images.append(item)
                if len(images) >= max_images:
                    break

    return {"query": query, "results": results, "images": images}
