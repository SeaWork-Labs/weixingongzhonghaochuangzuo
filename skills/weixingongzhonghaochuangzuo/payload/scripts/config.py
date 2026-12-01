#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
统一配置管理（无凭证版）

本 skill 不保存、不读取、不传输任何平台密钥或令牌。
配置只包含排版主题、抓取行为、原创自检阈值这类与内容生产相关的参数。

读取优先级：环境变量 > config.yaml > 代码默认值

主题体系与本地排版引擎 scripts/typeset/ 严格对齐：
  页面主题 lapis / forest / ocean / sunset / noir
  代码主题 solarized-light / vscode-dark / github / monokai / one-dark
（本地引擎零第三方依赖、可离线运行，全 skill 只保留这一套排版主题）
"""

import os
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent

# 与 scripts/typeset/themes.py 对齐，避免选到不支持的主题被静默回退
SUPPORTED_THEMES = ('lapis', 'forest', 'ocean', 'sunset', 'noir')
SUPPORTED_CODE_THEMES = ('solarized-light', 'vscode-dark', 'github', 'monokai', 'one-dark')

DEFAULT_THEME = 'lapis'
DEFAULT_CODE_THEME = 'solarized-light'


def get_version() -> str:
    """返回技能版本号。版本号固定写在 SKILL.md / _meta.json / config.yaml / README.md，统一为 1.1.0。"""
    return "1.1.0"


def load_yaml():
    """加载 config.yaml（可选；未装 pyyaml 或文件缺失时返回空 dict，静默降级）"""
    yml = SKILL_DIR / 'config.yaml'
    if not yml.exists():
        return {}
    try:
        import yaml
        with open(yml, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f) or {}
    except Exception:
        return {}


def _cfg(key, default=None):
    """统一取值：环境变量 > config.yaml > 默认值。config.yaml 支持点路径（如 typeset.theme）。"""
    env_val = os.environ.get(key)
    if env_val:
        return env_val
    data = load_yaml()
    if '.' in key:
        cur = data
        for part in key.split('.'):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                return default
        return cur if cur is not None else default
    return data.get(key, default)


def get_typeset_config():
    """获取排版配置（页面主题 + 代码主题），并对越界主题做兜底。"""
    theme = _cfg('WECHAT_TYPESET_THEME') or _cfg('typeset.theme', DEFAULT_THEME)
    code_theme = _cfg('WECHAT_TYPESET_CODE_THEME') or _cfg('typeset.code_theme', DEFAULT_CODE_THEME)
    return {
        'theme': theme if theme in SUPPORTED_THEMES else DEFAULT_THEME,
        'code_theme': code_theme if code_theme in SUPPORTED_CODE_THEMES else DEFAULT_CODE_THEME,
    }


def get_ingest_config():
    """获取素材抓取配置（线程数 / 重试 / 退避 / 超时）"""
    try:
        threads = int(_cfg('ingest.threads', 5))
    except (TypeError, ValueError):
        threads = 5
    try:
        max_retries = int(_cfg('ingest.max_retries', 3))
    except (TypeError, ValueError):
        max_retries = 3
    try:
        timeout = int(_cfg('ingest.timeout', 15))
    except (TypeError, ValueError):
        timeout = 15
    delays = _cfg('ingest.retry_delays', [1, 3, 7])
    if not isinstance(delays, (list, tuple)) or not delays:
        delays = [1, 3, 7]
    return {
        'threads': max(1, threads),
        'max_retries': max(1, max_retries),
        'retry_delays': list(delays),
        'timeout': max(1, timeout),
    }


def get_originality_config():
    """获取原创自检阈值（供 scripts/originality_check.py 使用）"""
    def _num(path, default):
        try:
            return float(_cfg(path, default))
        except (TypeError, ValueError):
            return default

    return {
        'max_ai_phrase_density': _num('originality.max_ai_phrase_density', 0.02),
        'max_paragraph_similarity': _num('originality.max_paragraph_similarity', 0.62),
        'max_sentence_length_cv': _num('originality.max_sentence_length_cv', 0.55),
        'min_sentence_length_cv': _num('originality.min_sentence_length_cv', 0.28),
        'min_citation_density': _num('originality.min_citation_density', 0.01),
        'min_unique_claim_ratio': _num('originality.min_unique_claim_ratio', 0.35),
    }


def select_theme_by_content(title: str = "", content: str = "") -> str:
    """
    根据文章内容自动选择页面主题（只返回引擎支持的 5 种之一）。

    评分制：命中关键词越多得分越高，全部落空时返回默认主题。
    """
    text = (title + " " + content).lower()

    keyword_map = {
        'ocean': ['财经', '金融', '投资', '股市', '基金', '宏观', '经济', '研报',
                  '财报', '上市公司', '行业', '政策', '数据', '深度', '分析', '商业洞察'],
        'noir': ['技术', '代码', '编程', '开发', '架构', 'api', '教程', '文档',
                 'python', 'javascript', '算法', '工程', '部署'],
        'forest': ['读书', '知识', '科普', '教育', '健康', '养生', '环保', '自然',
                   '心理', '历史', '文化', '学术', '研究'],
        'sunset': ['情感', '生活', '旅行', '美食', '成长', '励志', '女性', '亲子',
                   '节日', '故事', '人物', '随笔', '治愈'],
        'lapis': ['科技', 'ai', '人工智能', '商务', '职场', '管理', '效率', '工具',
                  '产品', '运营', '创业', '互联网'],
    }

    scores = {}
    for theme, keywords in keyword_map.items():
        score = sum(text.count(k) for k in keywords)
        if score:
            scores[theme] = score

    if not scores:
        return DEFAULT_THEME

    best = max(scores.items(), key=lambda kv: kv[1])[0]
    return best if best in SUPPORTED_THEMES else DEFAULT_THEME


if __name__ == '__main__':
    typeset = get_typeset_config()
    ingest = get_ingest_config()
    orig = get_originality_config()

    print(f"skill 版本: {get_version()}")
    print(f"skill 目录: {SKILL_DIR}")
    print("\n排版配置：")
    print(f"  页面主题: {typeset['theme']}")
    print(f"  代码主题: {typeset['code_theme']}")
    print("\n抓取配置：")
    print(f"  线程数: {ingest['threads']}  重试: {ingest['max_retries']}  超时: {ingest['timeout']}s")
    print("\n原创自检阈值：")
    for key, value in orig.items():
        print(f"  {key}: {value}")

    print("\n主题自动选择测试（仅输出支持的 5 种）：")
    cases = [
        ("2026年新能源行业投资机会分析", "财报 研报 上市公司 基金"),
        ("用 Python 写一个爬虫教程", "代码 开发 api 文档"),
        ("为什么我们越来越难专注", "心理 科普 研究 知识"),
        ("一个人旅行的第 30 天", "旅行 生活 故事 治愈"),
        ("AI 如何重塑职场效率", "人工智能 效率 工具 产品"),
        ("一篇没有明显倾向的内容", "常规内容"),
    ]
    for t, c in cases:
        print(f"  '{t}' → {select_theme_by_content(t, c)}")
