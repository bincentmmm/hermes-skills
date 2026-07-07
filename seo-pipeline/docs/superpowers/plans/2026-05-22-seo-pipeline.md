# SEO 竞品分析流水线 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建一个 5 步半自动 Python CLI 流水线，抓取 5 家竞品粘度计相关 blog、提取 SEO 关键词、分类、用 DeepSeek 生成 10 篇英文博客，最终通过 QQ 邮箱 SMTP 发送给运营人员审阅。

**Architecture:** 5 个独立可重跑的脚本（01–05），每步结果存为 JSON，关键词额外存 Excel；公共 retry 逻辑放在 `utils.py`；所有配置集中在 `config.py`。

**Tech Stack:** Python 3.12, firecrawl-py, openai (DeepSeek 兼容接口), openpyxl, tqdm, smtplib (标准库), pytest

---

## 文件结构

```
seo-pipeline/
├── config.py              # 所有配置（URL、API key、邮箱、过滤词等）
├── utils.py               # retry 装饰器 + errors.log 写入
├── 01_crawl.py            # Firecrawl 抓取 + 粘度计过滤
├── 02_extract.py          # DeepSeek 关键词提取 + Excel 输出
├── 03_categorize.py       # DeepSeek 关键词分类
├── 04_generate.py         # DeepSeek 博客生成
├── 05_send.py             # SMTP 邮件发送
├── requirements.txt       # 依赖列表
├── .gitignore             # 忽略 data/、config_local.py
└── tests/
    ├── test_utils.py
    ├── test_crawl.py
    ├── test_extract.py
    ├── test_categorize.py
    ├── test_generate.py
    └── test_send.py
```

---

## Task 1: 项目基础 (config, utils, requirements)

**Files:**
- Create: `seo-pipeline/config.py`
- Create: `seo-pipeline/utils.py`
- Create: `seo-pipeline/requirements.txt`
- Create: `seo-pipeline/.gitignore`
- Create: `seo-pipeline/tests/__init__.py`
- Create: `seo-pipeline/tests/test_utils.py`

- [ ] **Step 1: 写 test_utils.py（先写测试）**

```python
# tests/test_utils.py
import time
import pytest
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from utils import retry, log_error

def test_retry_succeeds_on_first_try():
    call_count = 0
    @retry(max_attempts=3, delay=0)
    def succeed():
        nonlocal call_count
        call_count += 1
        return "ok"
    assert succeed() == "ok"
    assert call_count == 1

def test_retry_retries_on_failure():
    call_count = 0
    @retry(max_attempts=3, delay=0)
    def fail_twice():
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            raise ValueError("not yet")
        return "ok"
    assert fail_twice() == "ok"
    assert call_count == 3

def test_retry_raises_after_max_attempts():
    @retry(max_attempts=2, delay=0)
    def always_fail():
        raise RuntimeError("boom")
    with pytest.raises(RuntimeError, match="boom"):
        always_fail()

def test_log_error_appends_to_file(tmp_path):
    log_file = str(tmp_path / "errors.log")
    log_error("https://example.com", "timeout", log_file)
    content = open(log_file).read()
    assert "https://example.com" in content
    assert "timeout" in content
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
cd /Users/ubbeg/seo-pipeline
python -m pytest tests/test_utils.py -v
```
Expected: `ModuleNotFoundError: No module named 'utils'`

- [ ] **Step 3: 创建 utils.py**

```python
# utils.py
import functools
import time
import os
from datetime import datetime

def retry(max_attempts=3, delay=5):
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except Exception:
                    if attempt < max_attempts - 1:
                        time.sleep(delay)
                    else:
                        raise
        return wrapper
    return decorator

def log_error(url: str, error: str, log_path: str = "data/errors.log"):
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(f"[{datetime.now().isoformat()}] {url} — {error}\n")
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
python -m pytest tests/test_utils.py -v
```
Expected: 4 tests PASS

- [ ] **Step 5: 创建其余基础文件**

`config.py`:
```python
# config.py
import os

COMPETITOR_URLS = [
    "https://rheonics.com",
    "https://www.hydramotion.com/en",
    "https://www.anton-paar.com/us-en/",
    "https://www.sofraser.com/",
    "https://www.marimex.de/en",
]

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "sk-...")
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_MODEL = "deepseek-chat"

EMAIL_SMTP_HOST = "smtp.qq.com"
EMAIL_SMTP_PORT = 465
EMAIL_USER = os.getenv("QQ_EMAIL_USER", "xxx@qq.com")
EMAIL_PASSWORD = os.getenv("QQ_EMAIL_PASSWORD", "")  # QQ 授权码，非登录密码
EMAIL_TO = os.getenv("QQ_EMAIL_TO", "xxx@qq.com")

BLOGS_PER_BATCH = 10

VISCOMETER_KEYWORDS = [
    "viscometer", "viscosity", "rheometer", "rheology",
    "inline viscosity", "process viscosity", "viscous",
]

DATA_DIR = "data"
```

`requirements.txt`:
```
firecrawl-py>=1.0.0
openai>=1.0.0
openpyxl>=3.1.0
tqdm>=4.0.0
pytest>=8.0.0
```

`.gitignore`:
```
data/
*.env
config_local.py
__pycache__/
.pytest_cache/
```

`tests/__init__.py`: (空文件，创建即可)

- [ ] **Step 6: 安装依赖**

```bash
pip install firecrawl-py openai tqdm pytest
```
Expected: 安装成功，`openpyxl` 已装无需重装。

- [ ] **Step 7: Commit**

```bash
cd /Users/ubbeg/seo-pipeline
git add config.py utils.py requirements.txt .gitignore tests/
git commit -m "feat: project setup — config, utils, requirements"
```

---

## Task 2: Stage 1 — 抓取（01_crawl.py）

**Files:**
- Create: `seo-pipeline/01_crawl.py`
- Create: `seo-pipeline/tests/test_crawl.py`

- [ ] **Step 1: 写 test_crawl.py**

```python
# tests/test_crawl.py
import importlib.util, os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# 用 importlib 导入以数字开头的模块
def load_crawl():
    spec = importlib.util.spec_from_file_location(
        "crawl", os.path.join(os.path.dirname(__file__), "..", "01_crawl.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

import pytest
from unittest.mock import MagicMock, patch

def test_is_viscometer_related_matches_keyword():
    crawl = load_crawl()
    assert crawl.is_viscometer_related("Inline Viscometer for Oil", "https://example.com/blog") is True

def test_is_viscometer_related_ignores_unrelated():
    crawl = load_crawl()
    assert crawl.is_viscometer_related("Density Meter Overview", "https://example.com/density") is False

def test_is_viscometer_related_matches_url():
    crawl = load_crawl()
    assert crawl.is_viscometer_related("Product Page", "https://example.com/viscosity-sensor") is True

def test_crawl_site_filters_and_returns_articles():
    crawl = load_crawl()
    mock_app = MagicMock()
    mock_app.crawl_url.return_value = {
        "data": [
            {
                "metadata": {"title": "Viscometer Guide", "url": "https://ex.com/viscometer"},
                "markdown": "A" * 600,
            },
            {
                "metadata": {"title": "Density Meter", "url": "https://ex.com/density"},
                "markdown": "B" * 600,
            },
        ]
    }
    results = crawl.crawl_site(mock_app, "https://ex.com")
    assert len(results) == 1
    assert results[0]["title"] == "Viscometer Guide"

def test_crawl_site_skips_short_content():
    crawl = load_crawl()
    mock_app = MagicMock()
    mock_app.crawl_url.return_value = {
        "data": [
            {
                "metadata": {"title": "Viscometry Basics", "url": "https://ex.com/viscometry"},
                "markdown": "short",
            },
        ]
    }
    results = crawl.crawl_site(mock_app, "https://ex.com")
    assert len(results) == 0
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
python -m pytest tests/test_crawl.py -v
```
Expected: `ModuleNotFoundError` 或 `AttributeError`

- [ ] **Step 3: 创建 01_crawl.py**

```python
# 01_crawl.py
import json
import os
import sys
from firecrawl import FirecrawlApp
import config
from utils import log_error

def is_viscometer_related(title: str, url: str) -> bool:
    text = (title + " " + url).lower()
    return any(kw.lower() in text for kw in config.VISCOMETER_KEYWORDS)

def crawl_site(app: FirecrawlApp, site_url: str) -> list:
    result = app.crawl_url(
        site_url,
        params={"limit": 200, "scrapeOptions": {"formats": ["markdown"]}},
    )
    articles = []
    for page in result.get("data", []):
        title = page.get("metadata", {}).get("title", "")
        page_url = page.get("metadata", {}).get("url", "")
        content = page.get("markdown", "")
        if is_viscometer_related(title, page_url) and len(content) > 500:
            articles.append({"url": page_url, "site": site_url, "title": title, "content": content})
    return articles

def main():
    firecrawl_key = os.getenv("FIRECRAWL_API_KEY", "")
    if not firecrawl_key:
        print("ERROR: Set FIRECRAWL_API_KEY environment variable.")
        sys.exit(1)

    app = FirecrawlApp(api_key=firecrawl_key)
    os.makedirs(config.DATA_DIR, exist_ok=True)
    all_articles = []

    for site_url in config.COMPETITOR_URLS:
        print(f"Crawling {site_url} ...")
        try:
            articles = crawl_site(app, site_url)
            print(f"  Total pages scanned → {len(articles)} viscometer articles kept")
            all_articles.extend(articles)
        except Exception as e:
            print(f"  ERROR: {e}")
            log_error(site_url, str(e))

    output_path = os.path.join(config.DATA_DIR, "01_articles.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(all_articles, f, ensure_ascii=False, indent=2)

    print(f"\nTotal articles saved: {len(all_articles)} → {output_path}")
    if input("Continue to keyword extraction? [y/n]: ").strip().lower() != "y":
        sys.exit(0)

if __name__ == "__main__":
    main()
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
python -m pytest tests/test_crawl.py -v
```
Expected: 5 tests PASS

- [ ] **Step 5: Commit**

```bash
git add 01_crawl.py tests/test_crawl.py
git commit -m "feat: stage 1 — firecrawl crawl with viscometer keyword filter"
```

---

## Task 3: Stage 2 — 关键词提取（02_extract.py）

**Files:**
- Create: `seo-pipeline/02_extract.py`
- Create: `seo-pipeline/tests/test_extract.py`

- [ ] **Step 1: 写 test_extract.py**

```python
# tests/test_extract.py
import importlib.util, os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def load_extract():
    spec = importlib.util.spec_from_file_location(
        "extract", os.path.join(os.path.dirname(__file__), "..", "02_extract.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

import pytest
from unittest.mock import MagicMock

FAKE_ARTICLE = {"url": "https://ex.com/visc", "site": "https://ex.com",
                "title": "Viscometer 101", "content": "X" * 500}

FAKE_DEEPSEEK_RESPONSE = json.dumps({
    "summary": "A great article about viscometers.",
    "keywords": [
        {"keyword": "inline viscometer", "intent": "commercial"},
        {"keyword": "viscosity measurement", "intent": "informational"},
    ]
})

def test_extract_keywords_parses_response():
    extract = load_extract()
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value.choices[0].message.content = FAKE_DEEPSEEK_RESPONSE
    result = extract.extract_keywords(mock_client, FAKE_ARTICLE)
    assert result["summary"] == "A great article about viscometers."
    assert len(result["keywords"]) == 2
    assert result["keywords"][0]["keyword"] == "inline viscometer"

def test_save_excel_creates_file(tmp_path):
    extract = load_extract()
    results = [
        {"title": "Art1", "site": "https://ex.com",
         "keywords": [{"keyword": "viscosity", "intent": "informational"}]},
    ]
    xlsx_path = str(tmp_path / "out.xlsx")
    extract.save_excel(results, xlsx_path)
    assert os.path.exists(xlsx_path)

def test_save_excel_has_correct_columns(tmp_path):
    import openpyxl
    extract = load_extract()
    results = [
        {"title": "Art1", "site": "https://ex.com",
         "keywords": [{"keyword": "viscosity", "intent": "informational"}]},
    ]
    xlsx_path = str(tmp_path / "out.xlsx")
    extract.save_excel(results, xlsx_path)
    wb = openpyxl.load_workbook(xlsx_path)
    ws = wb.active
    headers = [ws.cell(1, c).value for c in range(1, 5)]
    assert headers == ["Article Title", "Source Site", "Keyword", "Search Intent"]
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
python -m pytest tests/test_extract.py -v
```
Expected: `ModuleNotFoundError`

- [ ] **Step 3: 创建 02_extract.py**

```python
# 02_extract.py
import json
import os
import sys
import time
from openai import OpenAI
import openpyxl
from tqdm import tqdm
import config
from utils import log_error

def extract_keywords(client: OpenAI, article: dict) -> dict:
    prompt = (
        "Analyze this viscometer industry blog article. Return a JSON object with:\n"
        '- "summary": 3-sentence summary\n'
        '- "keywords": list of 10 SEO keywords, each as {"keyword": "...", "intent": "informational|commercial|transactional"}\n\n'
        f"Title: {article['title']}\n\nContent:\n{article['content'][:3000]}\n\n"
        "Return only valid JSON, no other text."
    )
    response = client.chat.completions.create(
        model=config.DEEPSEEK_MODEL,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
    )
    return json.loads(response.choices[0].message.content)

def save_excel(results: list, path: str):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Keywords"
    ws.append(["Article Title", "Source Site", "Keyword", "Search Intent"])
    for item in results:
        for kw in item.get("keywords", []):
            ws.append([item["title"], item["site"], kw["keyword"], kw["intent"]])
    wb.save(path)

def main():
    input_path = os.path.join(config.DATA_DIR, "01_articles.json")
    if not os.path.exists(input_path):
        print("ERROR: Run 01_crawl.py first.")
        sys.exit(1)

    with open(input_path, encoding="utf-8") as f:
        articles = json.load(f)

    client = OpenAI(api_key=config.DEEPSEEK_API_KEY, base_url=config.DEEPSEEK_BASE_URL)
    results = []

    for article in tqdm(articles, desc="Extracting keywords"):
        for attempt in range(3):
            try:
                extracted = extract_keywords(client, article)
                results.append({
                    "url": article["url"], "site": article["site"],
                    "title": article["title"],
                    "summary": extracted.get("summary", ""),
                    "keywords": extracted.get("keywords", []),
                })
                break
            except Exception as e:
                if attempt == 2:
                    print(f"\nSkipping {article['url']}: {e}")
                    log_error(article["url"], str(e))
                else:
                    time.sleep(5)

    json_path = os.path.join(config.DATA_DIR, "02_keywords.json")
    xlsx_path = os.path.join(config.DATA_DIR, "02_keywords.xlsx")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    save_excel(results, xlsx_path)

    all_kws = [kw["keyword"] for item in results for kw in item.get("keywords", [])]
    print(f"\nExtracted {len(all_kws)} keywords from {len(results)} articles")
    print("Sample:", ", ".join(all_kws[:15]))
    print(f"Excel: {xlsx_path}")

    if input("Continue to categorization? [y/n]: ").strip().lower() != "y":
        sys.exit(0)

if __name__ == "__main__":
    main()
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
python -m pytest tests/test_extract.py -v
```
Expected: 3 tests PASS

- [ ] **Step 5: Commit**

```bash
git add 02_extract.py tests/test_extract.py
git commit -m "feat: stage 2 — keyword extraction with DeepSeek + Excel output"
```

---

## Task 4: Stage 3 — 关键词分类（03_categorize.py）

**Files:**
- Create: `seo-pipeline/03_categorize.py`
- Create: `seo-pipeline/tests/test_categorize.py`

- [ ] **Step 1: 写 test_categorize.py**

```python
# tests/test_categorize.py
import importlib.util, os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def load_categorize():
    spec = importlib.util.spec_from_file_location(
        "categorize", os.path.join(os.path.dirname(__file__), "..", "03_categorize.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

from unittest.mock import MagicMock

FAKE_CATEGORIES_RESPONSE = json.dumps({
    "Viscosity Measurement Principles": ["viscosity measurement", "inline viscometer"],
    "Industrial Applications": ["process control", "oil viscosity"],
})

def test_categorize_keywords_parses_response():
    cat = load_categorize()
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value.choices[0].message.content = FAKE_CATEGORIES_RESPONSE
    result = cat.categorize_keywords(mock_client, ["viscosity measurement", "inline viscometer"])
    assert "Viscosity Measurement Principles" in result
    assert "inline viscometer" in result["Viscosity Measurement Principles"]

def test_categorize_keywords_returns_dict():
    cat = load_categorize()
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value.choices[0].message.content = FAKE_CATEGORIES_RESPONSE
    result = cat.categorize_keywords(mock_client, ["any keyword"])
    assert isinstance(result, dict)
    for v in result.values():
        assert isinstance(v, list)
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
python -m pytest tests/test_categorize.py -v
```
Expected: `ModuleNotFoundError`

- [ ] **Step 3: 创建 03_categorize.py**

```python
# 03_categorize.py
import json
import os
import sys
from openai import OpenAI
import config
from utils import log_error

def categorize_keywords(client: OpenAI, keywords: list) -> dict:
    kw_text = "\n".join(f"- {kw}" for kw in keywords)
    prompt = (
        "You are an SEO expert for industrial viscometer products.\n"
        "Group the following keywords into 5–10 meaningful SEO topic categories.\n"
        "Return a JSON object where keys are category names and values are lists of keywords.\n\n"
        f"Keywords:\n{kw_text}\n\nReturn only valid JSON, no other text."
    )
    response = client.chat.completions.create(
        model=config.DEEPSEEK_MODEL,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
    )
    return json.loads(response.choices[0].message.content)

def main():
    input_path = os.path.join(config.DATA_DIR, "02_keywords.json")
    if not os.path.exists(input_path):
        print("ERROR: Run 02_extract.py first.")
        sys.exit(1)

    with open(input_path, encoding="utf-8") as f:
        keyword_data = json.load(f)

    all_keywords = list({kw["keyword"] for item in keyword_data for kw in item.get("keywords", [])})
    print(f"Categorizing {len(all_keywords)} unique keywords ...")

    client = OpenAI(api_key=config.DEEPSEEK_API_KEY, base_url=config.DEEPSEEK_BASE_URL)
    categories = categorize_keywords(client, all_keywords)

    output_path = os.path.join(config.DATA_DIR, "03_categories.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(categories, f, ensure_ascii=False, indent=2)

    print("\nCategories:")
    for cat, kws in categories.items():
        preview = ", ".join(kws[:4])
        extra = f" ... +{len(kws)-4} more" if len(kws) > 4 else ""
        print(f"  [{cat}]  {preview}{extra}")

    if input("Continue to blog generation? [y/n]: ").strip().lower() != "y":
        sys.exit(0)

if __name__ == "__main__":
    main()
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
python -m pytest tests/test_categorize.py -v
```
Expected: 2 tests PASS

- [ ] **Step 5: Commit**

```bash
git add 03_categorize.py tests/test_categorize.py
git commit -m "feat: stage 3 — keyword categorization with DeepSeek"
```

---

## Task 5: Stage 4 — 博客生成（04_generate.py）

**Files:**
- Create: `seo-pipeline/04_generate.py`
- Create: `seo-pipeline/tests/test_generate.py`

- [ ] **Step 1: 写 test_generate.py**

```python
# tests/test_generate.py
import importlib.util, os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def load_generate():
    spec = importlib.util.spec_from_file_location(
        "generate", os.path.join(os.path.dirname(__file__), "..", "04_generate.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

from unittest.mock import MagicMock

FAKE_BLOG = json.dumps({
    "title": "How Inline Viscometers Improve Process Control",
    "meta_description": "Discover how inline viscometers deliver real-time viscosity data to optimize industrial processes.",
    "keywords_used": ["inline viscometer", "process control"],
    "body": "## Introduction\nInline viscometers are essential...\n\n## Benefits\nReal-time data...",
})

def test_generate_blog_returns_correct_keys():
    gen = load_generate()
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value.choices[0].message.content = FAKE_BLOG
    result = gen.generate_blog(mock_client, "Process Control", ["inline viscometer", "process control"])
    assert "title" in result
    assert "meta_description" in result
    assert "body" in result
    assert "keywords_used" in result
    assert result["category"] == "Process Control"

def test_generate_blog_attaches_category():
    gen = load_generate()
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value.choices[0].message.content = FAKE_BLOG
    result = gen.generate_blog(mock_client, "Industrial Apps", ["viscosity"])
    assert result["category"] == "Industrial Apps"
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
python -m pytest tests/test_generate.py -v
```
Expected: `ModuleNotFoundError`

- [ ] **Step 3: 创建 04_generate.py**

```python
# 04_generate.py
import json
import os
import sys
import time
from openai import OpenAI
from tqdm import tqdm
import config
from utils import log_error

def generate_blog(client: OpenAI, category: str, keywords: list) -> dict:
    kw_str = ", ".join(keywords[:8])
    prompt = (
        "Write a professional SEO-optimized English blog post for intellistone-sci.com, "
        "a viscometer manufacturer targeting industrial buyers.\n\n"
        f"Topic category: {category}\n"
        f"Target keywords: {kw_str}\n\n"
        "Requirements:\n"
        "- title: compelling, includes primary keyword\n"
        "- meta_description: 150–160 characters\n"
        "- body: 800–1200 words, with H2 subheadings, in markdown\n"
        "- Natural keyword integration (not stuffed)\n"
        "- Professional B2B tone\n\n"
        'Return a JSON object with keys: "title", "meta_description", "keywords_used", "body"\n'
        "Return only valid JSON, no other text."
    )
    response = client.chat.completions.create(
        model=config.DEEPSEEK_MODEL,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
    )
    blog = json.loads(response.choices[0].message.content)
    blog["category"] = category
    return blog

def main():
    input_path = os.path.join(config.DATA_DIR, "03_categories.json")
    if not os.path.exists(input_path):
        print("ERROR: Run 03_categorize.py first.")
        sys.exit(1)

    with open(input_path, encoding="utf-8") as f:
        categories = json.load(f)

    client = OpenAI(api_key=config.DEEPSEEK_API_KEY, base_url=config.DEEPSEEK_BASE_URL)
    blogs = []

    # 按关键词数量排序取前 BLOGS_PER_BATCH 个类别
    sorted_cats = sorted(categories.items(), key=lambda x: len(x[1]), reverse=True)
    targets = sorted_cats[:config.BLOGS_PER_BATCH]

    for category, keywords in tqdm(targets, desc="Generating blogs"):
        for attempt in range(3):
            try:
                blog = generate_blog(client, category, keywords)
                blogs.append(blog)
                break
            except Exception as e:
                if attempt == 2:
                    print(f"\nSkipping '{category}': {e}")
                    log_error(category, str(e))
                else:
                    time.sleep(5)

    output_path = os.path.join(config.DATA_DIR, "04_blogs.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(blogs, f, ensure_ascii=False, indent=2)

    print(f"\nGenerated {len(blogs)} blogs:")
    for i, blog in enumerate(blogs, 1):
        preview = blog.get("body", "")[:150].replace("\n", " ")
        print(f"\n[{i}] {blog.get('title', 'Untitled')}")
        print(f"     Keywords: {', '.join(blog.get('keywords_used', []))}")
        print(f"     Preview: {preview}...")

    if input("\nSend to email? [y/n]: ").strip().lower() != "y":
        print("Stopped. Run 05_send.py when ready.")
        sys.exit(0)

if __name__ == "__main__":
    main()
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
python -m pytest tests/test_generate.py -v
```
Expected: 2 tests PASS

- [ ] **Step 5: Commit**

```bash
git add 04_generate.py tests/test_generate.py
git commit -m "feat: stage 4 — blog generation with DeepSeek"
```

---

## Task 6: Stage 5 — 邮件发送（05_send.py）

**Files:**
- Create: `seo-pipeline/05_send.py`
- Create: `seo-pipeline/tests/test_send.py`

- [ ] **Step 1: 写 test_send.py**

```python
# tests/test_send.py
import importlib.util, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def load_send():
    spec = importlib.util.spec_from_file_location(
        "send", os.path.join(os.path.dirname(__file__), "..", "05_send.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

FAKE_BLOGS = [
    {
        "title": "Viscometer Selection Guide",
        "category": "Product Selection",
        "meta_description": "How to choose the right viscometer.",
        "keywords_used": ["viscometer", "viscosity"],
        "body": "## Introduction\nChoosing a viscometer requires...",
    }
]

def test_build_html_contains_title():
    send = load_send()
    html = send.build_html(FAKE_BLOGS)
    assert "Viscometer Selection Guide" in html

def test_build_html_contains_keywords():
    send = load_send()
    html = send.build_html(FAKE_BLOGS)
    assert "viscometer" in html.lower()

def test_build_html_contains_meta():
    send = load_send()
    html = send.build_html(FAKE_BLOGS)
    assert "How to choose the right viscometer." in html

def test_build_html_is_valid_html():
    send = load_send()
    html = send.build_html(FAKE_BLOGS)
    assert html.startswith("<html>")
    assert html.endswith("</html>")
```

- [ ] **Step 2: 运行测试，确认失败**

```bash
python -m pytest tests/test_send.py -v
```
Expected: `ModuleNotFoundError`

- [ ] **Step 3: 创建 05_send.py**

```python
# 05_send.py
import json
import os
import smtplib
import sys
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import config

def build_html(blogs: list) -> str:
    parts = ["<html><body style='font-family:sans-serif;max-width:800px;margin:auto;padding:20px'>"]
    parts.append(f"<h1 style='border-bottom:2px solid #333;padding-bottom:10px'>"
                 f"SEO Blog Batch — {len(blogs)} Articles</h1>")

    for i, blog in enumerate(blogs, 1):
        title = blog.get("title", "Untitled")
        meta = blog.get("meta_description", "")
        keywords = ", ".join(blog.get("keywords_used", []))
        category = blog.get("category", "")
        body_html = blog.get("body", "").replace("\n", "<br>")

        parts.append(f"""
<div style='margin:30px 0;padding:20px;border:1px solid #ddd;border-radius:8px'>
  <h2 style='color:#1a1a1a;margin-top:0'>[{i}] {title}</h2>
  <p style='color:#666'><strong>Category:</strong> {category}</p>
  <p style='background:#f5f5f5;padding:8px;border-radius:4px'><strong>Meta:</strong> {meta}</p>
  <p><strong>Keywords:</strong> {keywords}</p>
  <hr style='border:none;border-top:1px solid #eee'>
  <div style='line-height:1.6'>{body_html}</div>
</div>""")

    parts.append("</body></html>")
    return "".join(parts)

def send_email(html: str, blog_count: int):
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"[SEO Blogs] {blog_count} articles — intellistone-sci.com"
    msg["From"] = config.EMAIL_USER
    msg["To"] = config.EMAIL_TO
    msg.attach(MIMEText(html, "html", "utf-8"))

    with smtplib.SMTP_SSL(config.EMAIL_SMTP_HOST, config.EMAIL_SMTP_PORT) as server:
        server.login(config.EMAIL_USER, config.EMAIL_PASSWORD)
        server.sendmail(config.EMAIL_USER, config.EMAIL_TO, msg.as_string())

def main():
    input_path = os.path.join(config.DATA_DIR, "04_blogs.json")
    if not os.path.exists(input_path):
        print("ERROR: Run 04_generate.py first.")
        sys.exit(1)

    with open(input_path, encoding="utf-8") as f:
        blogs = json.load(f)

    print(f"Sending {len(blogs)} blogs to {config.EMAIL_TO} ...")
    html = build_html(blogs)
    send_email(html, len(blogs))
    print("Email sent successfully!")

if __name__ == "__main__":
    main()
```

- [ ] **Step 4: 运行测试，确认通过**

```bash
python -m pytest tests/test_send.py -v
```
Expected: 4 tests PASS

- [ ] **Step 5: 完整测试套件全跑一遍**

```bash
python -m pytest tests/ -v
```
Expected: 所有测试通过（共 16 个）

- [ ] **Step 6: Commit**

```bash
git add 05_send.py tests/test_send.py
git commit -m "feat: stage 5 — HTML email send via QQ SMTP"
```

---

## 使用前配置

填写 `config.py` 中的真实值，或用环境变量（推荐）：

```bash
export FIRECRAWL_API_KEY="your-firecrawl-key"
export DEEPSEEK_API_KEY="your-deepseek-key"
export QQ_EMAIL_USER="xxx@qq.com"
export QQ_EMAIL_PASSWORD="your-qq-auth-code"   # QQ 邮箱"授权码"，在 QQ 邮箱设置→账户→POP3/SMTP 开启后生成
export QQ_EMAIL_TO="xxx@qq.com"
```

## 完整运行流程

```bash
python 01_crawl.py       # 抓取 → 审阅文章数 → y
python 02_extract.py     # 提取关键词 → 审阅 Excel → y
python 03_categorize.py  # 分类 → 审阅类别 → y
python 04_generate.py    # 生成博客预览 → y
python 05_send.py        # 发送到 QQ 邮箱
```
