#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
原创性自检 — 本地离线运行，零第三方依赖，不联网、不上传任何内容。

定位说明（重要）：
  本脚本衡量的是"这篇稿子自身的原创含量是否足够"，用于**提升**原创性。
  它不提供、也永远不会提供任何规避原创检测、降低查重率、改写他人稿件以掩盖复制的功能。
  逻辑很简单：原创含量高的稿件自然能通过原创检测；试图绕过检测的稿件，迟早会被人工与算法一起识破。

检测维度：
  1. 模板套话密度    —— 通用空话占比过高，说明内容没有信息增量
  2. 段落自相似度    —— 段落之间反复说同一件事，说明有效信息稀薄
  3. 句长节奏        —— 句长过于均匀是机器生成的典型特征
  4. 事实锚点密度    —— 缺具体数字/专名/时间，说明没有一手信息
  5. 来源引用密度    —— 引用了事实却不标来源，是原创声明被拒的常见原因
  6. 信息增量比      —— 去掉套话后，剩下多少是"只有这篇才有的内容"

用法：
    python scripts/originality_check.py article.md
    python scripts/originality_check.py article.md --json
    cat article.md | python scripts/originality_check.py
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

try:
    from config import get_originality_config
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from config import get_originality_config


# 通用模板套话库：这些表达本身没错，但密集出现=内容空转
TEMPLATE_PHRASES = [
    "在这个快速变化的时代", "随着时代的不断发展", "在当今社会", "日益凸显",
    "众所周知", "不难发现", "毋庸置疑", "综上所述", "由此可见", "换句话说",
    "值得一提的是", "需要注意的是", "不可否认", "从某种意义上说",
    "赋能", "抓手", "闭环", "对齐", "沉淀", "打法", "颗粒度", "组合拳",
    "全方位", "多维度", "深层次", "进一步", "有效地", "极大地", "显著地",
    "具有重要意义", "发挥着重要作用", "带来了深远的影响", "值得我们深思",
    "首先其次最后", "一方面另一方面", "不仅仅是", "更重要的是",
    "让我们一起", "携手共进", "共同探索", "未来可期",
]

# 事实锚点：具体数字、专名、时间、引述，是一手信息的标志
FACT_ANCHORS = [
    (r"\d+(?:\.\d+)?\s*(?:%|％)", "percent"),
    (r"\d{4}\s*年(?:\d{1,2}\s*月)?", "date"),
    (r"\d+(?:\.\d+)?\s*(?:亿|万|千|倍|个百分点|元|美元|亿美?元)", "quantity"),
    (r"(?:根据|据|来源|引自|数据来自)[^，。；]{2,20}", "citation_lead"),
    (r"《[^》]{2,30}》", "document"),
    (r"(?:报告|公告|财报|年报|白皮书|统计|调研|访谈)显示", "source_signal"),
]

SENTENCE_SPLIT = re.compile(r"(?<=[。！？；!?])\s*|\n+")
CJK = re.compile(r"[\u4e00-\u9fff]")


def read_input(path: str | None) -> str:
    """从文件或 stdin 读取文本，统一处理编码。"""
    if path:
        p = Path(path)
        if not p.exists():
            raise SystemExit(f"错误: 文件不存在: {p}")
        return p.read_text(encoding="utf-8", errors="ignore")
    if sys.stdin.isatty():
        print("请粘贴正文内容（按 Ctrl+D / Ctrl+Z 结束）:", file=sys.stderr)
    try:
        data = sys.stdin.buffer.read()
    except KeyboardInterrupt:
        raise SystemExit("\n已取消")
    for enc in ("utf-8", "utf-8-sig", "gbk", "cp936", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="ignore")


def strip_markdown(text: str) -> str:
    """去掉 Markdown 标记，只保留可读正文。"""
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"`[^`]*`", "", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.M)
    text = re.sub(r"^\s{0,3}[-*+]\s+", "", text, flags=re.M)
    text = re.sub(r"^\s{0,3}>\s?", "", text, flags=re.M)
    text = re.sub(r"^\s*\|.*\|\s*$", "", text, flags=re.M)
    text = re.sub(r"[*_~]{1,3}", "", text)
    return text


def sentences_of(text: str) -> list[str]:
    parts = [s.strip() for s in SENTENCE_SPLIT.split(text) if s and s.strip()]
    return [p for p in parts if CJK.search(p) or len(p) >= 8]


def paragraphs_of(text: str) -> list[str]:
    blocks = re.split(r"\n\s*\n", strip_markdown(text))
    return [b.strip() for b in blocks if len(b.strip()) >= 30]


def bigrams(s: str) -> set[str]:
    core = "".join(CJK.findall(s))
    return {core[i:i + 2] for i in range(len(core) - 1)}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def check_template_density(text: str, body: str) -> dict:
    """模板套话密度：命中字数 / 正文字数。"""
    total = max(len(CJK.findall(body)), 1)
    hits, chars = [], 0
    for phrase in TEMPLATE_PHRASES:
        n = text.count(phrase)
        if n:
            hits.append({"phrase": phrase, "count": n})
            chars += n * len(phrase)
    hits.sort(key=lambda x: -x["count"])
    return {
        "density": round(chars / total, 4),
        "hit_total": sum(h["count"] for h in hits),
        "top_phrases": hits[:8],
    }


def check_paragraph_similarity(paras: list[str]) -> dict:
    """相邻 + 全局段落相似度：检测反复复述同一件事。"""
    if len(paras) < 2:
        return {"max": 0.0, "avg": 0.0, "pairs": [], "sample": 2}
    grams = [bigrams(p) for p in paras]
    pairs = []
    for i in range(len(grams)):
        for j in range(i + 1, len(grams)):
            sim = jaccard(grams[i], grams[j])
            pairs.append({"i": i + 1, "j": j + 1, "sim": round(sim, 3)})
    pairs.sort(key=lambda x: -x["sim"])
    sims = [p["sim"] for p in pairs]
    return {
        "max": round(max(sims), 4),
        "avg": round(sum(sims) / len(sims), 4),
        "high_pairs": pairs[:5],
        "sample": len(paras),
    }


def check_sentence_rhythm(sents: list[str]) -> dict:
    """句长变异系数 CV：过低=机械均匀，过高=节奏失控。"""
    if len(sents) < 5:
        return {"cv": 0.0, "avg_len": 0.0, "short_ratio": 0.0, "sample": len(sents)}
    lens = [len(s) for s in sents]
    mean = sum(lens) / len(lens)
    cv = statistics.pstdev(lens) / mean if mean else 0.0
    short = sum(1 for n in lens if n <= 12) / len(lens)
    return {
        "cv": round(cv, 4),
        "avg_len": round(mean, 1),
        "short_ratio": round(short, 4),
        "sample": len(sents),
    }


def check_fact_anchors(body: str, sents: list[str]) -> dict:
    """事实锚点：有锚点的句子占比，以及锚点类型分布。"""
    if not sents:
        return {"ratio": 0.0, "types": {}, "sample": 0}
    types: dict[str, int] = {}
    anchored = 0
    for s in sents:
        found = False
        for pattern, name in FACT_ANCHORS:
            if re.search(pattern, s):
                types[name] = types.get(name, 0) + 1
                found = True
        if found:
            anchored += 1
    return {
        "ratio": round(anchored / len(sents), 4),
        "types": types,
        "sample": len(sents),
    }


def check_citation_density(text: str, sents: list[str]) -> dict:
    """来源标注密度：引用了事实就要标来源，否则原创声明容易被驳。"""
    if not sents:
        return {"ratio": 0.0, "markers": 0, "sample": 0}
    markers = len(re.findall(
        r"(?:根据|据|来源|引自|数据来自|转引自)\s*[《\"“]?[^，。；\n]{2,40}",
        text
    )) + len(re.findall(r"\[\d+\]|\[\^[^\]]+\]", text))
    return {
        "ratio": round(markers / len(sents), 4),
        "markers": markers,
        "sample": len(sents),
    }


def check_information_gain(body: str, template_chars: int, sents: list[str]) -> dict:
    """信息增量比：正文去掉套话与纯过渡句后，剩余的实质内容占比。"""
    if not sents:
        return {"ratio": 0.0, "sample": 0}
    transition = re.compile(r"^(?:下面|接下来|然后|最后|首先|其次|再者|另外|此外|总之|因此|所以|那么)[，,、]?")
    substantive = 0
    for s in sents:
        core = transition.sub("", s).strip()
        has_anchor = any(re.search(p, core) for p, _ in FACT_ANCHORS)
        is_template = any(ph in core for ph in TEMPLATE_PHRASES)
        if len(core) >= 15 and (has_anchor or not is_template):
            substantive += 1
    ratio = substantive / len(sents)
    # 套话占比过高时，对增量比做惩罚
    total = max(len(CJK.findall(body)), 1)
    ratio *= max(0.0, 1.0 - min(1.0, (template_chars / total) * 3))
    return {"ratio": round(ratio, 4), "sample": len(sents)}


def build_findings(metrics: dict, thresholds: dict) -> list[dict]:
    """把指标和阈值比对，生成带修复建议的问题清单。"""
    findings = []

    t = metrics["template_density"]
    if t["density"] > thresholds["max_ai_phrase_density"]:
        findings.append({
            "level": "HIGH" if t["density"] > thresholds["max_ai_phrase_density"] * 2 else "MEDIUM",
            "dimension": "模板套话密度",
            "value": t["density"],
            "limit": thresholds["max_ai_phrase_density"],
            "advice": "删掉没有信息量的套话，换成具体事实、数字或场景。套话不传递信息，只会稀释原创含量。",
        })

    p = metrics["paragraph_similarity"]
    if p["max"] > thresholds["max_paragraph_similarity"]:
        findings.append({
            "level": "MEDIUM",
            "dimension": "段落自相似度",
            "value": p["max"],
            "limit": thresholds["max_paragraph_similarity"],
            "advice": "存在高度相似的段落，合并或删掉重复表述，把省下的篇幅给新的论据。",
        })

    r = metrics["sentence_rhythm"]
    if r["sample"] >= 5:
        if r["cv"] < thresholds["min_sentence_length_cv"]:
            findings.append({
                "level": "MEDIUM",
                "dimension": "句长节奏",
                "value": r["cv"],
                "limit": thresholds["min_sentence_length_cv"],
                "advice": "句长过于均匀是机器文本的典型特征。把部分长句拆成短句，或把两句合并，制造长短交错。",
            })
        elif r["cv"] > thresholds["max_sentence_length_cv"]:
            findings.append({
                "level": "LOW",
                "dimension": "句长节奏",
                "value": r["cv"],
                "limit": thresholds["max_sentence_length_cv"],
                "advice": "句长波动偏大，检查是否有过长的复合句，拆分以提升手机端可读性。",
            })

    f = metrics["fact_anchors"]
    if f["ratio"] < 0.25 and f["sample"] >= 8:
        findings.append({
            "level": "MEDIUM",
            "dimension": "事实锚点密度",
            "value": f["ratio"],
            "limit": 0.25,
            "advice": "缺少具体数字、时间、文件名称等事实锚点。补上可核验的细节，这是原创含量最直接的证据。",
        })

    c = metrics["citation_density"]
    if c["ratio"] < thresholds["min_citation_density"] and f["ratio"] > 0.15:
        findings.append({
            "level": "HIGH",
            "dimension": "来源引用密度",
            "value": c["ratio"],
            "limit": thresholds["min_citation_density"],
            "advice": "文中出现了事实性内容却没有标注来源。引用必标出处，这是原创声明能否成立的前置条件。",
        })

    g = metrics["information_gain"]
    if g["ratio"] < thresholds["min_unique_claim_ratio"] and g["sample"] >= 8:
        findings.append({
            "level": "HIGH",
            "dimension": "信息增量比",
            "value": g["ratio"],
            "limit": thresholds["min_unique_claim_ratio"],
            "advice": "实质内容占比过低。问自己：读者看完能带走什么别处看不到的东西？答不上来就重写切角。",
        })

    return findings


def grade(findings: list[dict]) -> tuple[str, str]:
    levels = [f["level"] for f in findings]
    if "HIGH" in levels:
        return "REWRITE", "原创含量不足，建议重写或补充一手信息后再提交"
    if levels.count("MEDIUM") >= 2:
        return "REVISE", "存在明显原创性短板，需针对性修改后再提交"
    if levels:
        return "MINOR", "整体达标，按建议微调即可"
    return "PASS", "各项原创性指标达标"


def analyze(text: str) -> dict:
    body = strip_markdown(text)
    sents = sentences_of(body)
    paras = paragraphs_of(text)

    thresholds = get_originality_config()
    tpl = check_template_density(text, body)

    metrics = {
        "template_density": tpl,
        "paragraph_similarity": check_paragraph_similarity(paras),
        "sentence_rhythm": check_sentence_rhythm(sents),
        "fact_anchors": check_fact_anchors(body, sents),
        "citation_density": check_citation_density(text, sents),
        "information_gain": check_information_gain(body, tpl["hit_total"], sents),
    }
    findings = build_findings(metrics, thresholds)
    status, summary = grade(findings)

    return {
        "status": status,
        "summary": summary,
        "char_count": len(CJK.findall(body)),
        "sentence_count": len(sents),
        "paragraph_count": len(paras),
        "metrics": metrics,
        "findings": findings,
        "thresholds": thresholds,
        "disclaimer": "本工具用于提升原创含量，不提供任何规避原创检测或降低查重率的功能。",
    }


def render(report: dict) -> str:
    icons = {"PASS": "✅", "MINOR": "🟡", "REVISE": "🟠", "REWRITE": "🔴"}
    m = report["metrics"]
    lines = [
        "=" * 56,
        f"原创性自检报告   {icons.get(report['status'], '·')} {report['status']}",
        "=" * 56,
        f"结论：{report['summary']}",
        f"体量：{report['char_count']} 字 / {report['sentence_count']} 句 / {report['paragraph_count']} 段",
        "",
        "【指标】",
        f"  模板套话密度   {m['template_density']['density']:.4f}"
        f"   命中 {m['template_density']['hit_total']} 处",
        f"  段落自相似度   最高 {m['paragraph_similarity']['max']:.3f}"
        f"   均值 {m['paragraph_similarity']['avg']:.3f}",
        f"  句长节奏       CV {m['sentence_rhythm']['cv']:.3f}"
        f"   均长 {m['sentence_rhythm']['avg_len']} 字",
        f"  事实锚点密度   {m['fact_anchors']['ratio']:.3f}"
        f"   类型 {m['fact_anchors']['types'] or '无'}",
        f"  来源引用密度   {m['citation_density']['ratio']:.4f}"
        f"   标注 {m['citation_density']['markers']} 处",
        f"  信息增量比     {m['information_gain']['ratio']:.3f}",
        "",
    ]

    if m["template_density"]["top_phrases"]:
        lines.append("【高频套话】")
        for item in m["template_density"]["top_phrases"]:
            lines.append(f"  「{item['phrase']}」× {item['count']}")
        lines.append("")

    if report["findings"]:
        lines.append("【待改进】")
        for f in report["findings"]:
            lines.append(f"  [{f['level']}] {f['dimension']}：{f['value']}（阈值 {f['limit']}）")
            lines.append(f"        → {f['advice']}")
        lines.append("")
    else:
        lines.append("【待改进】无。各项指标均在阈值内。")
        lines.append("")

    lines.append("【提交原创声明前的自检】")
    lines.append("  □ 核心观点是自己的，不是转述别人的结论")
    lines.append("  □ 引用的数据、观点均已标注来源")
    lines.append("  □ 引用部分占比合理，主体内容是自己的分析")
    lines.append("  □ 如果原作者看到这篇，不会认为这是他的东西")
    lines.append("")
    lines.append(f"注：{report['disclaimer']}")
    return "\n".join(lines)


def main(argv: list | None = None) -> int:
    # 保证 Windows 控制台下中文正常输出
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    parser = argparse.ArgumentParser(
        description="原创性自检（本地离线，用于提升原创含量）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="本工具不提供规避原创检测或降低查重率的任何功能。",
    )
    parser.add_argument("input", nargs="?", help="Markdown 文件路径（省略则从 stdin 读取）")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)

    text = read_input(args.input)
    if not text.strip():
        print("错误: 无输入内容", file=sys.stderr)
        return 1

    report = analyze(text)
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else render(report))
    return 0 if report["status"] in ("PASS", "MINOR") else 2


if __name__ == "__main__":
    sys.exit(main())
