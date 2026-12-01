#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
交付打包 — 把成稿整理成一份可直接交付的文件夹，跨平台运行。

打包内容：project.json、正文稿（03_writing）、视觉资产（04_visuals）、
排版成品（05_layout）、质检报告（07_quality），外加一份交接清单。

本 skill 不包含任何平台下发能力，打包产物供人工在公众号后台操作使用。

用法：
    python scripts/package_delivery.py <项目目录>
    python scripts/package_delivery.py <项目目录> -o <输出目录>
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

PROJECT_DIRS = ["00_brief", "01_sources", "02_facts", "03_writing",
                "04_visuals", "05_layout", "06_delivery", "07_quality"]

# 打包时实际搬运的目录（ briefing 与素材中间产物不进交付包）
BUNDLE_ITEMS = ["project.json", "02_facts", "03_writing", "04_visuals", "05_layout", "07_quality"]

HANDOFF_CHECKS = [
    "正文已过成稿自检（scripts/precheck.py）",
    "原创性已过自检（scripts/originality_check.py）",
    "引用的数据与观点均已标注来源",
    "封面图已就位，且图片体积符合公众号上传限制（≤2MB，封面建议 ≤800KB）",
    "排版 HTML 已生成，样式为内联（公众号编辑器不支持外链 CSS 与 script）",
    "正文图片为本地文件或可直接上传的文件，不含外部外链",
]


def bundle(root: Path, out: Path) -> list[str]:
    out.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    for rel in BUNDLE_ITEMS:
        src = root / rel
        if not src.exists():
            continue
        dst = out / src.name
        if src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(src, dst)
        copied.append(src.name)
    return copied


def write_manifest(root: Path, out: Path, copied: list[str], version: str) -> Path:
    payload = {
        "project": root.name,
        "skill_version": version,
        "status": "delivery-ready",
        "note": "交付包供人工在公众号后台操作使用；本 skill 不提供任何自动下发能力。",
        "bundled": copied,
        "handoff_checklist": HANDOFF_CHECKS,
    }
    manifest = out / "delivery-manifest.json"
    manifest.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    checklist = out / "交接清单.md"
    lines = [
        f"# 交付清单：{root.name}",
        "",
        f"- skill 版本：{version}",
        f"- 包含内容：{', '.join(copied) if copied else '（无）'}",
        "",
        "## 交付前确认",
        "",
        *(f"- [ ] {item}" for item in HANDOFF_CHECKS),
        "",
        "> 本 skill 不包含平台下发能力，请在公众号后台人工完成后续操作。",
    ]
    checklist.write_text("\n".join(lines), encoding="utf-8")
    return manifest


def main(argv: list | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(description="交付打包（整理成稿与资产）")
    parser.add_argument("project", help="项目目录")
    parser.add_argument("-o", "--output", help="输出目录，默认 <项目>/06_delivery/package")
    args = parser.parse_args(argv)

    root = Path(args.project)
    if not root.exists():
        print(f"错误: 项目目录不存在: {root}", file=sys.stderr)
        return 1

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        from config import get_version
        version = get_version()
    except Exception:
        version = "unknown"

    out = Path(args.output) if args.output else root / "06_delivery" / "package"
    copied = bundle(root, out)
    write_manifest(root, out, copied, version)

    missing = [d for d in PROJECT_DIRS if not (root / d).exists()]
    print(f"✅ 交付包已生成：{out.resolve()}")
    print(f"   包含：{', '.join(copied) if copied else '（无）'}")
    if missing:
        print(f"   提示：项目缺少标准目录 {', '.join(missing)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
