#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
环境体检 — 跨平台（Windows / macOS / Linux）运行前自检。

检查项：
  1. 操作系统与 Python 版本（要求 ≥3.8）
  2. 标准输出 / 文件系统编码（Windows 中文环境常见乱码根源）
  3. 核心依赖（零依赖即可排版，以下均为可选增强）
  4. skill 目录可写性（项目与报告要能落盘）
  5. 各脚本语法可编译

用法：
    python scripts/doctor.py
    python scripts/doctor.py --json
"""

from __future__ import annotations

import argparse
import json
import os
import py_compile
import platform
import shutil
import sys
import tempfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"

# 可选依赖：缺失不影响核心能力，只影响对应增强功能
OPTIONAL_DEPS = [
    ("requests", "素材抓取（网络下载）"),
    ("bs4", "素材抓取（HTML 解析）"),
    ("lxml", "素材抓取（解析器加速）"),
    ("PIL", "图片体积优化"),
    ("yaml", "config.yaml 配置读取"),
    ("pygments", "代码块高亮增强"),
]

CROSS_PLATFORM_NOTES = {
    "win32": [
        "命令示例用 python（不是 python3）；PowerShell 与 CMD 均可。",
        "若终端中文乱码，先执行 chcp 65001，或设置 PYTHONIOENCODING=utf-8。",
        "路径分隔用 / 或 \\ 均可，脚本内部统一使用 pathlib 处理。",
    ],
    "darwin": [
        "命令示例用 python3；系统自带 Python 版本可能偏旧，建议 3.9+。",
        "终端默认 UTF-8，无需额外设置。",
    ],
    "linux": [
        "命令示例用 python3；无头服务器上图片与浏览器相关能力可能不可用。",
        "建议设置 LANG=C.UTF-8 保证中文输出正常。",
    ],
}


def check_python() -> dict:
    v = sys.version_info
    return {
        "ok": v >= (3, 8),
        "version": f"{v.major}.{v.minor}.{v.micro}",
        "executable": sys.executable,
        "requirement": ">=3.8",
    }


def check_platform() -> dict:
    system = sys.platform
    return {
        "ok": True,
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "notes": CROSS_PLATFORM_NOTES.get(system, ["未针对当前系统做特殊说明，按 POSIX 兼容处理。"]),
    }


def check_encoding() -> dict:
    """Windows 中文环境最常见的问题：stdout 是 cp936/gbk，输出中文崩溃或乱码。"""
    issues = []
    stdout_enc = getattr(sys.stdout, "encoding", None) or "unknown"
    fs_enc = sys.getfilesystemencoding()
    if stdout_enc.lower().replace("-", "") not in ("utf8", "utf-8", "unknown"):
        issues.append(f"标准输出编码为 {stdout_enc}，中文可能乱码或报错")
    if fs_enc.lower().replace("-", "") not in ("utf8", "utf-8"):
        issues.append(f"文件系统编码为 {fs_enc}，处理中文路径可能失败")
    # 实测一次中文写入
    try:
        with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8", suffix=".txt") as f:
            f.write("中文编码测试 chinese encoding test")
            tmp = f.name
        Path(tmp).read_text(encoding="utf-8")
        Path(tmp).unlink()
    except Exception as exc:
        issues.append(f"UTF-8 读写实测失败: {exc}")
    return {
        "ok": not issues,
        "stdout_encoding": stdout_enc,
        "filesystem_encoding": fs_enc,
        "issues": issues,
        "hint": "Windows 可执行 chcp 65001，或设置环境变量 PYTHONIOENCODING=utf-8",
    }


def check_deps() -> dict:
    found, missing = [], []
    for module, purpose in OPTIONAL_DEPS:
        try:
            __import__(module)
            found.append({"module": module, "purpose": purpose})
        except ImportError:
            missing.append({"module": module, "purpose": purpose})
    return {"ok": True, "available": found, "missing": missing, "note": "全部为可选项，缺失不阻塞写作与排版"}


def check_writable() -> dict:
    issues = []
    for name in ("projects", "reports"):
        target = SKILL_DIR / name
        try:
            target.mkdir(parents=True, exist_ok=True)
            probe = target / ".writable_probe"
            probe.write_text("probe", encoding="utf-8")
            probe.unlink()
        except Exception as exc:
            issues.append(f"{target}: {exc}")
    return {"ok": not issues, "skill_dir": str(SKILL_DIR), "issues": issues}


def check_compile() -> dict:
    """把所有脚本编译一遍，避免交付带语法错误的代码（跨 Python 版本兼容）。"""
    errors = []
    for py_file in SCRIPTS_DIR.rglob("*.py"):
        try:
            py_compile.compile(str(py_file), doraise=True, quiet=1)
        except py_compile.PyCompileError as exc:
            errors.append(f"{py_file.name}: {exc}")
    # 清理编译产物
    for pyc in SKILL_DIR.rglob("__pycache__"):
        shutil.rmtree(pyc, ignore_errors=True)
    return {"ok": not errors, "errors": errors[:10]}


def render(report: dict) -> str:
    lines = ["=" * 56, "环境体检报告", "=" * 56]
    p = report["platform"]
    lines.append(f"系统：{p['system']} {p['release']} ({p['machine']})")
    for note in p["notes"]:
        lines.append(f"      · {note}")
    lines.append("")

    py = report["python"]
    lines.append(f"[{'OK ' if py['ok'] else 'FAIL'}] Python {py['version']}（要求 {py['requirement']}）")

    enc = report["encoding"]
    lines.append(f"[{'OK ' if enc['ok'] else 'WARN'}] 编码 stdout={enc['stdout_encoding']} fs={enc['filesystem_encoding']}")
    for issue in enc["issues"]:
        lines.append(f"        · {issue}")
    if not enc["ok"]:
        lines.append(f"        · 建议：{enc['hint']}")

    dep = report["dependencies"]
    lines.append(f"[ OK ] 可选依赖：已装 {len(dep['available'])} / 缺 {len(dep['missing'])}")
    for item in dep["missing"]:
        lines.append(f"        · 缺 {item['module']} → {item['purpose']}")
    if dep["missing"]:
        lines.append("        · 安装：pip install -r requirements.txt（不装也能写作与排版）")

    wr = report["writable"]
    lines.append(f"[{'OK ' if wr['ok'] else 'FAIL'}] 目录可写：{wr['skill_dir']}")
    for issue in wr["issues"]:
        lines.append(f"        · {issue}")

    cp = report["compile"]
    lines.append(f"[{'OK ' if cp['ok'] else 'FAIL'}] 脚本语法编译")
    for err in cp["errors"]:
        lines.append(f"        · {err}")

    lines.append("")
    lines.append("=" * 56)
    if report["blocking"]:
        lines.append(f"❌ 存在 {len(report['blocking'])} 项阻塞问题：{', '.join(report['blocking'])}")
    else:
        lines.append("✅ 核心能力可用：写作、排版、质检、原创自检均可离线运行")
    return "\n".join(lines)


def main(argv: list | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(description="跨平台环境体检")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)

    report = {
        "platform": check_platform(),
        "python": check_python(),
        "encoding": check_encoding(),
        "dependencies": check_deps(),
        "writable": check_writable(),
        "compile": check_compile(),
    }
    # 只有这几项会真正阻塞内容生产
    blocking = []
    if not report["python"]["ok"]:
        blocking.append("python版本过低")
    if not report["compile"]["ok"]:
        blocking.append("脚本语法错误")
    if not report["writable"]["ok"]:
        blocking.append("目录不可写")
    report["blocking"] = blocking

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render(report))
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main())
