# 排版与交付

排版目标：让读者在手机屏幕上迅速找到**标题、重点、证据、转折、结论**。

本 skill 不含发布能力。本单元的产物是**可直接粘贴进公众号编辑器的 HTML + 素材 + 质检报告**，由用户自行在后台发布。

## 一、排版技术约束

- 使用标准 HTML5
- 关键视觉样式**内联**（微信编辑器会过滤外部 CSS）
- **不注入可执行脚本**（微信禁止）
- 不依赖外部 CSS 才能正常显示核心正文
- 表格必须考虑窄屏阅读
- 图片路径和替代文本明确
- 先生成 → 再自检 → 再交付

## 二、本地排版引擎

引擎位于 `scripts/typeset/`，**零第三方依赖、可离线运行**（仅代码高亮增强需可选装 pygments）。

### 可用主题

| 主题 | 风格 | 适合 |
| --- | --- | --- |
| `lapis` | 青金石蓝，沉稳商务 | 科技、商务、职场、AI |
| `forest` | 森林绿，自然清新 | 知识、科普、健康、教育 |
| `ocean` | 海洋蓝，专业沉稳 | 财经、深度分析、行业研究 |
| `sunset` | 日落橙，温馨活力 | 生活、情感、旅行、故事 |
| `noir` | 暗夜深色，护眼夜读 | 技术文档、代码向内容 |

代码高亮：`solarized-light` / `vscode-dark` / `github` / `monokai` / `one-dark`

### 命令

```bash
PYTHON=<受管 python 路径>
SCRIPTS=<skill 目录>/scripts

# 列出主题
$PYTHON $SCRIPTS/typeset/cli.py --list-themes

# 排版（输出到文件）
$PYTHON $SCRIPTS/typeset/cli.py article.md --theme ocean -o article.html

# 指定代码高亮
$PYTHON $SCRIPTS/typeset/cli.py article.md --theme noir --code-theme monokai -o article.html

# 输出完整 HTML（含 section 包装）
$PYTHON $SCRIPTS/typeset/cli.py article.md --full-html -o article.html
```

主题留空时，由 `config.select_theme_by_content()` 按内容自动选择（只返回上述 5 种）。

---

## 三、公众号排版注意事项（平台限制，非本 skill 行为）

以下是对"最终发布效果"的提醒，帮助用户把 HTML 粘进编辑器后少踩坑；本 skill 本身不调用任何平台接口：

- 封面图建议 ≤800KB，正文图建议 ≤600KB，单张上限 **2MB**（超出报 40006/45001）
- 单篇正文图建议 **≤20 张**，过多影响 App 端加载
- 单篇建议 **≤5 万字**，超长建议拆分
- 正文图片若用外链，在 App 端可能不显示，建议用户发布前在编辑器内替换为微信素材库图片

---

## 四、交付物

| 形态 | 内容 | 用途 |
| --- | --- | --- |
| **成稿 HTML** | 内联样式、无脚本的公众号正文 HTML | 直接粘贴进公众号编辑器 |
| **素材包** | 封面图、正文图、配图生成提示 | 用户上传到素材库后替换链接 |
| **质检报告** | 四道质量门结果（见 `QA.md`） | 发布前自查 |
| **原创性自检报告** | `scripts/originality_check.py` 输出（见 `ORIGINALITY.md`） | 提交原创声明前自查 |

> 交付即结束。本 skill 不追踪"是否已发布"，也不虚构任何发布状态。

### 归档（本地，可选）

- 文章 → `reports/YYYYMMDD_标题.md`
- 预览 HTML → `reports/YYYYMMDD_标题.html`
- 质检 / 原创报告 → `reports/YYYYMMDD_标题_qa.json`
