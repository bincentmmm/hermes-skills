# SEO 竞品内容分析流水线 — 设计文档

**日期：** 2026-05-22  
**项目：** seo-pipeline  
**目标网站：** intellistone-sci.com  

---

## 背景与目标

通过抓取 5 家竞品网站的 blog 内容，提取并分类 SEO 关键词，最终批量生成公司英文博客草稿，以邮件形式发送至运营人员信箱，由人工筛选后发布。

**竞品网站：**
- https://rheonics.com
- https://www.hydramotion.com/en
- https://www.anton-paar.com/us-en/
- https://www.sofraser.com/
- https://www.marimex.de/en

---

## 架构概览

5 个独立 Python 脚本 + 1 个配置文件，顺序执行，每步结束前暂停等待用户确认。

```
seo-pipeline/
├── config.py
├── 01_crawl.py
├── 02_extract.py
├── 03_categorize.py
├── 04_generate.py
├── 05_send.py
└── data/
    ├── 01_articles.json
    ├── 02_keywords.json
    ├── 02_keywords.xlsx
    ├── 03_categories.json
    ├── 04_blogs.json
    └── errors.log
```

---

## 各阶段设计

### Stage 1 — `01_crawl.py` 抓取

- **工具：** Firecrawl
- **输入：** `config.py` 中的竞品 URL 列表
- **逻辑：** 对每个域名执行 crawl，自动发现所有 blog 文章页，提取标题和正文；**仅保留标题或 URL 中包含粘度计相关关键词的文章**（过滤词表见 `config.py` 的 `VISCOMETER_KEYWORDS`）
- **输出：** `data/01_articles.json`，每条记录：`{url, site, title, content}`
- **审阅节点：** 打印每个竞品总抓取数 vs 过滤后保留数，等待用户输入 `y` 确认继续

### Stage 2 — `02_extract.py` 关键词提取

- **工具：** DeepSeek API (`deepseek-chat`)
- **输入：** `data/01_articles.json`
- **逻辑：** 逐篇调用 DeepSeek，prompt 要求返回 3 句话摘要 + 10 个 SEO 关键词（含搜索意图标注：informational / commercial / transactional）
- **输出：**
  - `data/02_keywords.json`（供后续脚本读取）
  - `data/02_keywords.xlsx`（列：文章标题、来源网站、关键词、搜索意图）
- **审阅节点：** 终端打印关键词总览，等待用户确认

### Stage 3 — `03_categorize.py` 关键词分类

- **工具：** DeepSeek API
- **输入：** `data/02_keywords.json`
- **逻辑：** 将所有关键词合并后一次发给 DeepSeek，要求归纳 5–10 个主题类别，每个类别附属关键词列表
- **输出：** `data/03_categories.json`
- **审阅节点：** 按类别打印关键词清单，等待用户确认

### Stage 4 — `04_generate.py` 博客生成

- **工具：** DeepSeek API
- **输入：** `data/03_categories.json`
- **逻辑：** 按分类生成英文博客，每篇 800–1200 词，包含标题、meta description、H2 结构正文、目标关键词列表；每批生成 10 篇
- **输出：** `data/04_blogs.json`
- **审阅节点：** 打印每篇标题 + 首段预览，等待用户确认后才触发发送

### Stage 5 — `05_send.py` 邮件发送

- **工具：** Python `smtplib`（QQ 邮箱 SMTP）
- **输入：** `data/04_blogs.json`
- **逻辑：** 将 10 篇博客格式化为 HTML 邮件（每篇一个区块：标题、关键词、正文），通过 QQ 邮箱 SMTP 发送
- **输出：** 终端打印发送成功确认

---

## 配置文件 `config.py`

```python
COMPETITOR_URLS = [
    "https://rheonics.com",
    "https://www.hydramotion.com/en",
    "https://www.anton-paar.com/us-en/",
    "https://www.sofraser.com/",
    "https://www.marimex.de/en",
]

DEEPSEEK_API_KEY = "sk-..."
DEEPSEEK_MODEL = "deepseek-chat"

EMAIL_SMTP_HOST = "smtp.qq.com"
EMAIL_SMTP_PORT = 465
EMAIL_USER = "xxx@qq.com"
EMAIL_PASSWORD = "..."   # QQ 邮箱授权码（非登录密码）
EMAIL_TO = "xxx@qq.com"

BLOGS_PER_BATCH = 10

# 只保留与粘度计相关的文章（标题或 URL 含以下任一关键词）
VISCOMETER_KEYWORDS = [
    "viscometer", "viscosity", "rheometer", "rheology",
    "inline viscosity", "process viscosity", "viscous",
]
```

---

## 错误处理

| 场景 | 处理方式 |
|---|---|
| Firecrawl 抓取某篇失败 | 跳过并记录到 `data/errors.log`，不中断流程 |
| DeepSeek API 超时/限流 | 自动重试 3 次，间隔 5 秒，仍失败则跳过并记录 |
| 上一步输出文件不存在 | 报错提示先运行前置脚本，立即退出 |

---

## 依赖库

| 库 | 用途 |
|---|---|
| `firecrawl-py` | 网页抓取 |
| `openai` | DeepSeek API 调用（兼容 OpenAI 接口） |
| `openpyxl` | 写 Excel 文件 |
| `tqdm` | 进度条 |
| `smtplib` + `email` | 发送邮件（Python 标准库，无需安装） |

---

## 运行流程

```bash
python 01_crawl.py      # 抓取 → 审阅文章数量 → y
python 02_extract.py    # 提取关键词 → 审阅 Excel → y
python 03_categorize.py # 分类 → 审阅类别清单 → y
python 04_generate.py   # 生成博客 → 审阅标题+首段 → y
python 05_send.py       # 发送邮件到 QQ 邮箱
```
