#!/usr/bin/env python3
"""
微信公众号文章爬虫

将微信公号文章转换为 Markdown + 本地图片

用法:
    python main.py <文章 URL> [输出目录]
    
默认输出到工作空间下的 docs 目录
"""
import sys
import os
import re
from datetime import datetime
from pathlib import Path

# 允许以 `python scripts/ingest/main.py` 从任意工作目录调用
_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

# Windows 控制台默认 cp936，中文标题会崩溃或乱码
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass


def _import_pipeline():
    """同时支持 `python -m scripts.ingest.main` 与直接运行两种调用方式。"""
    try:
        from .scraper import fetch_article, extract_article_content, html_to_markdown
        from .images import extract_images, save_images_and_update_html
    except ImportError:
        from scraper import fetch_article, extract_article_content, html_to_markdown
        from images import extract_images, save_images_and_update_html
    return fetch_article, extract_article_content, html_to_markdown, extract_images, save_images_and_update_html


# 默认输出目录：skill 根目录下的素材目录（不写到 skill 之外）
DEFAULT_OUTPUT_DIR = str(_SCRIPT_DIR.parent.parent / "sources")

# Windows 文件名非法字符
_UNSAFE_FILENAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_filename(title: str, fallback: str = "wechat-article") -> str:
    """生成跨平台安全的文件名。"""
    name = _UNSAFE_FILENAME.sub("_", title or "").strip().strip(".")
    return name[:50].strip() or fallback


def main():
    if len(sys.argv) < 2:
        print("用法：python scripts/ingest/main.py <文章 URL> [输出目录]")
        print(f"默认输出目录：{DEFAULT_OUTPUT_DIR}")
        sys.exit(1)
    
    article_url = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_OUTPUT_DIR
    
    # 创建输出目录
    os.makedirs(output_dir, exist_ok=True)
    
    print(f"抓取文章：{article_url}")

    fetch_article, extract_article_content, html_to_markdown, extract_images, save_images_and_update_html = _import_pipeline()

    # 1. 抓取文章
    html = fetch_article(article_url)
    if not html:
        print("❌ 抓取失败")
        sys.exit(1)
    
    print("✅ 抓取成功")
    
    # 2. 提取内容
    article = extract_article_content(html, article_url)
    print(f"📰 标题：{article['title']}")
    if article['author']:
        print(f"✍️ 作者：{article['author']}")
    if article['publish_date']:
        print(f"📅 发布：{article['publish_date']}")
    
    # 3. 提取并下载图片
    print("🖼️  提取图片...")
    images = extract_images(article['raw_html'], article_url)
    print(f"📸 找到 {len(images)} 张图片")
    
    if images:
        image_mapping = save_images_and_update_html(images, output_dir, article_url)
    else:
        image_mapping = {}
    
    # 4. 转换为 Markdown
    print("📝 转换 Markdown...")
    markdown_content = html_to_markdown(article['content_html'], article_url, image_mapping)
    
    # 添加元数据头部
    frontmatter = []
    frontmatter.append(f"# {article['title']}")
    frontmatter.append("")
    if article['author']:
        frontmatter.append(f"**作者**: {article['author']}")
    if article['publish_date']:
        frontmatter.append(f"**发布时间**: {article['publish_date']}")
    frontmatter.append(f"**原文链接**: {article_url}")
    frontmatter.append(f"**抓取时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    frontmatter.append("")
    frontmatter.append("---")
    frontmatter.append("")
    
    final_content = '\n'.join(frontmatter) + markdown_content
    
    # 5. 保存文件（文件名做跨平台清洗）
    safe_title = safe_filename(article['title'])

    md_filename = f"{safe_title}.md"
    md_path = os.path.join(output_dir, md_filename)
    
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write(final_content)
    
    print(f"✅ 保存成功：{md_path}")
    print(f"📁 图片目录：{os.path.join(output_dir, 'images/')}")


if __name__ == '__main__':
    main()
