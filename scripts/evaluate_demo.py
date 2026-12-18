"""Run a small end-to-end evaluation of the demo mode.

This does NOT call a real LLM or Tavily.  It boots the FastAPI app with
DEMO_MODE=1, sends 10 requests through the same HTTP endpoints the frontend
uses, and writes a Markdown report to docs/evaluation.md.
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

# Must be set before importing app.config / app.main.
os.environ["DEMO_MODE"] = "1"
os.environ["STORAGE_BACKEND"] = "local"
os.environ["RATE_LIMIT_PER_MINUTE"] = "0"  # 评测会连续发 10 条请求，关闭限流

from app import config  # noqa: E402

_temp_dir = tempfile.TemporaryDirectory(prefix="ai-chef-eval-")
config.DB_DIR = Path(_temp_dir.name) / "db"
config.UPLOAD_DIR = Path(_temp_dir.name) / "uploads"
config.MAX_UPLOAD_MB = 5

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.markdown_filter import _is_direct_image_url  # noqa: E402

IMAGE_RE = re.compile(r"!\[[^\]]*\]\(([^)\n]+)\)")
SAMPLE_IMAGE = ROOT / "frontend" / "public" / "sample-fridge.png"


def build_cases(image_url: str) -> list[dict]:
    return [
        {"name": "文本-问候", "kind": "text", "message": "你好", "keywords": ["演示模式", "番茄炒蛋"]},
        {"name": "文本-看食材", "kind": "text", "message": "帮我看看能做什么", "keywords": ["推荐", "番茄炒蛋"]},
        {"name": "文本-推荐", "kind": "text", "message": "推荐一道简单的菜", "keywords": ["推荐", "番茄炒蛋"]},
        {"name": "文本-食材清单", "kind": "text", "message": "我有鸡蛋和番茄", "keywords": ["推荐", "番茄炒蛋"]},
        {"name": "追问-详细做法", "kind": "text", "message": "详细说说番茄炒蛋的做法", "keywords": ["详细做法", "番茄"]},
        {"name": "追问-怎么做", "kind": "text", "message": "番茄炒蛋怎么做", "keywords": ["详细做法", "番茄"]},
        {"name": "追问-做法", "kind": "text", "message": "详细做法是什么", "keywords": ["详细做法", "番茄"]},
        {"name": "图片-识别", "kind": "image", "message": "帮我看看能做什么", "image_url": image_url, "keywords": ["演示模式", "番茄炒蛋"]},
        {"name": "图片-食材", "kind": "image", "message": "这些食材能做什么", "image_url": image_url, "keywords": ["演示模式", "番茄炒蛋"]},
        {"name": "图片-推荐", "kind": "image", "message": "推荐一道菜", "image_url": image_url, "keywords": ["演示模式", "番茄炒蛋"]},
    ]


def main() -> int:
    client = TestClient(app)

    upload = client.post(
        "/api/v1/files/upload",
        files={"file": ("sample-fridge.png", SAMPLE_IMAGE.read_bytes(), "image/png")},
    )
    if upload.status_code != 200:
        print("sample image upload failed:", upload.status_code, upload.text)
        return 1
    image_url = upload.json()["url"]

    cases = build_cases(image_url)
    rows = []
    ok_stream = 0
    ok_structure = 0
    links_total = 0
    links_valid = 0
    total_time = 0.0

    for index, case in enumerate(cases, start=1):
        payload = {
            "message": case["message"],
            "thread_id": f"eval-{index}",
        }
        if case.get("image_url"):
            payload["image_url"] = case["image_url"]

        started = time.perf_counter()
        response = client.post("/api/v1/chat/stream", json=payload)
        elapsed = time.perf_counter() - started
        total_time += elapsed

        text = response.text
        stream_ok = response.status_code == 200 and bool(text) and "[错误]" not in text
        structure_ok = all(keyword in text for keyword in case["keywords"])
        if stream_ok:
            ok_stream += 1
        if structure_ok:
            ok_structure += 1

        links = IMAGE_RE.findall(text)
        valid = [link for link in links if _is_direct_image_url(link)]
        links_total += len(links)
        links_valid += len(valid)

        rows.append({
            "index": index,
            "name": case["name"],
            "kind": case["kind"],
            "input": case["message"],
            "stream_ok": stream_ok,
            "structure_ok": structure_ok,
            "links": len(links),
            "valid_links": len(valid),
            "seconds": elapsed,
        })

    n = len(cases)
    link_rate = (links_valid / links_total) if links_total else None
    avg_seconds = total_time / n if n else 0.0

    lines = [
        "# 演示模式评测结果",
        "",
        f"- 运行日期：{date.today().isoformat()}",
        "- 运行模式：`DEMO_MODE=1`（预置回答回放，不调用真实模型与 Tavily）",
        f"- 样本数：{n}（7 条文本 + 3 条带图片）",
        "",
        "## 汇总",
        "",
        "| 指标 | 结果 |",
        "| :--- | :--- |",
        f"| 流式完成率 | {ok_stream}/{n} = {ok_stream / n:.0%} |",
        f"| 回答结构完整率（关键词命中） | {ok_structure}/{n} = {ok_structure / n:.0%} |",
        f"| 图片链接有效率 | {links_valid}/{links_total} = {(link_rate or 0):.0%} |",
        f"| 平均耗时 | {avg_seconds:.2f}s |",
        "",
        "> 说明：演示模式评测验证的是**接口链路、流式输出、请求校验、Demo 回放与历史**；"
        "它不代表真实大模型的回答质量。真实模式需配置 DashScope 与 Tavily Key 后单独评测。",
        "",
        "## 明细",
        "",
        "| # | 类型 | 用例 | 输入 | 流式 | 结构 | 图片链接 | 耗时 |",
        "| :---: | :--- | :--- | :--- | :---: | :---: | :---: | :---: |",
    ]
    for row in rows:
        links_cell = f"{row['valid_links']}/{row['links']}"
        lines.append(
            f"| {row['index']} | {row['kind']} | {row['name']} | {row['input']} | "
            f"{'✓' if row['stream_ok'] else '✗'} | {'✓' if row['structure_ok'] else '✗'} | "
            f"{links_cell} | {row['seconds']:.2f}s |"
        )
    lines.append("")

    out_path = ROOT / "docs" / "evaluation.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")

    print(f"samples: {n}")
    print(f"stream completion: {ok_stream}/{n}")
    print(f"structure keywords: {ok_structure}/{n}")
    print(f"valid image links: {links_valid}/{links_total}")
    print(f"avg seconds: {avg_seconds:.2f}")
    print(f"report: {out_path}")
    _temp_dir.cleanup()
    return 0 if (ok_stream == n and ok_structure == n and links_valid == links_total) else 1


if __name__ == "__main__":
    raise SystemExit(main())
