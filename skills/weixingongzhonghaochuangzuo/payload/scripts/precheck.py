#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
成稿自检 — 提交前的质量门，跨平台运行。

检查内容：稿件是否成形、是否有套话堆积、小节标题是否过长、视觉资产是否就位。
标准目录结构（与 bootstrap.py、package_delivery.py、project_inspect.py 完全一致）：
  00_brief / 01_sources / 02_facts / 03_writing / 04_visuals / 05_layout / 06_delivery / 07_quality

用法：
    python scripts/precheck.py <项目目录>
    python scripts/precheck.py <项目目录> --json

退出码：0=PASS/WARN，1=FAIL（存在硬性错误）。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PROJECT_DIRS = ["00_brief", "01_sources", "02_facts", "03_writing",
                "04_visuals", "05_layout", "06_delivery", "07_quality"]

# 套话堆积：出现 3 次以上提示
FILLER_TERMS = [
    "在这个快速变化的时代", "随着时代的不断发展", "在当今社会",
    "赋能", "抓手", "闭环", "颗粒度", "组合拳",
    "毋庸置疑", "不难发现", "众所周知", "综上所述",
    "具有重要意义", "发挥着重要作用", "带来了深远的影响",
]

MIN_CHARS = 300          # 成稿下限（只拦空稿；公众号正文建议 1200 字以上）
MAX_HEADING_CHARS = 32   # 手机端小节标题过长会折行
IMAGE_SUFFIXES = ("*.png", "*.jpg", "*.jpeg", "*.webp", "*.gif")


def collect_text(root: Path) -> tuple[str, list[Path]]:
    files = list((root / "03_writing").glob("*.md")) + list((root / "05_layout").glob("*.html"))
    text = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in files)
    return text, files


def find_assets(root: Path) -> list[Path]:
    visual = root / "04_visuals"
    if not visual.exists():
        return []
    return [p for suffix in IMAGE_SUFFIXES for p in visual.glob(suffix)]


def run(root: Path) -> dict:
    if not root.exists():
        return {"status": "FAIL", "errors": [f"项目目录不存在: {root}"], "warnings": [],
                "files": 0, "chars": 0, "assets": 0, "project": root.name,
                "note": "本报告是质量门，不是事实正确性的保证。"}

    errors: list[str] = []
    warnings: list[str] = []

    text, files = collect_text(root)
    if not files:
        errors.append("未找到稿件（03_writing/*.md 或 05_layout/*.html）")
    elif len(text.strip()) < MIN_CHARS:
        errors.append(f"正文过短（{len(text.strip())} 字，成稿下限 {MIN_CHARS} 字）")

    for term in FILLER_TERMS:
        n = text.count(term)
        if n >= 3:
            warnings.append(f"套话堆积：「{term}」× {n}")

    for heading in re.findall(r"(?m)^##\s+(.+)$", text):
        stripped = heading.strip()
        if len(stripped) > MAX_HEADING_CHARS:
            warnings.append(f"小节标题过长（{len(stripped)} 字）：{stripped[:MAX_HEADING_CHARS]}…")

    assets = find_assets(root)
    if files and not assets:
        warnings.append("04_visuals 下没有封面或配图资产")

    missing = [d for d in PROJECT_DIRS if not (root / d).exists()]
    if missing:
        warnings.append(f"标准目录缺失：{', '.join(missing)}")

    status = "FAIL" if errors else ("WARN" if warnings else "PASS")
    return {
        "status": status,
        "errors": errors,
        "warnings": warnings,
        "files": len(files),
        "chars": len(text.strip()),
        "assets": len(assets),
        "project": root.name,
        "note": "本报告是质量门，不是事实正确性的保证。",
    }


def write_report(root: Path, result: dict) -> Path:
    report = root / "07_quality" / "precheck.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# 成稿自检：{result['status']}",
        "",
        f"- 项目：{result['project']}",
        f"- 稿件：{result['files']} 个文件 / {result['chars']} 字",
        f"- 视觉资产：{result['assets']} 个",
        f"- 错误：{len(result['errors'])}　警告：{len(result['warnings'])}",
        "",
        *(f"- ERROR: {x}" for x in result["errors"]),
        *(f"- WARN: {x}" for x in result["warnings"]),
        "",
        f"> {result['note']}",
    ]
    report.write_text("\n".join(lines), encoding="utf-8")
    return report


def main(argv: list | None = None) -> int:
    # Windows 控制台默认 cp936，中文输出会崩溃或乱码
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(description="成稿自检（提交前质量门）")
    parser.add_argument("project", help="项目目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)

    root = Path(args.project)
    result = run(root)

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if result["status"] == "FAIL" else 0

    if result["status"] == "FAIL" and not root.exists():
        print(f"错误: {result['errors'][0]}", file=sys.stderr)
        return 1

    report = write_report(root, result)
    mark = {"PASS": "✅", "WARN": "🟡", "FAIL": "🔴"}[result["status"]]
    print(f"{mark} 成稿自检：{result['status']}")
    for x in result["errors"]:
        print(f"  ERROR: {x}")
    for x in result["warnings"]:
        print(f"  WARN:  {x}")
    print(f"报告：{report.resolve()}")
    return 1 if result["status"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
