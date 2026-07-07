# 竞品情报抽取与分析 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 seo-pipeline 上新增并行竞品情报轨道：深度抓取 4 类实体 → 共现分析 → 导出 Word 对手资料库 + `competitor_matrix.json` 供 04_generate.py 使用。

**Architecture:** 方案 A。`01_crawl.py` 升级输出 `brand`/`page_type`；新增 `02b_entities.py`(LLM 抽实体)、`03b_analyze.py`(双语特征词+共现矩阵)、`06_report.py`(python-docx)。`04_generate.py` 与 `run_pipeline.py` 改造接入。现有关键词/博客流程不动。

**Tech Stack:** Python, firecrawl-py, openai SDK(DeepSeek), python-docx, pytest。测试用 `importlib.util.spec_from_file_location` 加载数字命名脚本 + MagicMock 模拟 LLM。

---

## 文件结构

| 文件 | 职责 | 操作 |
|---|---|---|
| `config.py` | 合并竞品 URL、`BRAND_MAP`、`PAGE_TYPE_PATHS` | Modify |
| `feature_dict.py` | 双语特征词种子词典 + 合并工具 | Create |
| `01_crawl.py` | 加 `brand_for_url`/`classify_page_type`/路径发现 | Modify |
| `02b_entities.py` | LLM 按 page_type 抽 4 类实体 | Create |
| `03b_analyze.py` | 特征词扫描+LLM发现、共现矩阵、competitor_matrix.json | Create |
| `06_report.py` | 生成 by_brand / by_industry Word 报告 | Create |
| `04_generate.py` | 加载 competitor_matrix.json 注入 prompt | Modify |
| `run_pipeline.py` | 编排新阶段 + 缓存跳过 | Modify |
| `requirements.txt` | 加 python-docx | Modify |
| `tests/test_*.py` | 各阶段单测 | Create |

---

## Task 1: config 合并 URL + 品牌映射 + 路径桶

**Files:**
- Modify: `config.py`
- Test: `tests/test_config_intel.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_config_intel.py
import importlib.util, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import config

def test_competitor_urls_merged_and_deduped():
    urls = config.COMPETITOR_URLS
    assert any("brookfieldengineering.com" in u for u in urls)
    assert any("cambridgeviscosity.com" in u for u in urls)
    assert any("anton-paar.com" in u for u in urls)   # 旧的保留
    assert len(urls) == len(set(urls))                # 去重

def test_brand_map_has_known_domains():
    assert config.BRAND_MAP["rheonics.com"] == "Rheonics"
    assert config.BRAND_MAP["marimex.de"] == "Marimex"

def test_page_type_paths_defined():
    assert "/products" in config.PAGE_TYPE_PATHS["product"]
    assert "/blog" in config.PAGE_TYPE_PATHS["content"]
    assert "/industries" in config.PAGE_TYPE_PATHS["industry"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_config_intel.py -v`
Expected: FAIL（`AttributeError: module 'config' has no attribute 'BRAND_MAP'`）

- [ ] **Step 3: 修改 config.py**

把 `COMPETITOR_URLS` 替换为合并去重列表，并新增 `BRAND_MAP`、`PAGE_TYPE_PATHS`：

```python
COMPETITOR_URLS = list(dict.fromkeys([
    # 旧 5 个
    "https://rheonics.com",
    "https://www.hydramotion.com/en",
    "https://www.anton-paar.com/us-en/",
    "https://www.sofraser.com/",
    "https://www.marimex.de/en",
    # 新 18 个
    "https://www.hydramotion.com",
    "https://sys.nelsontech.com/hydramotion-inline-viscometers/",
    "https://www.brookfieldengineering.com/products/viscometers/in-line-process-viscometers",
    "https://www.unchainedlabs.com/honeybun/",
    "https://rheonics.com/",
    "https://rheonics.com/products/srv/",
    "https://www.promix-solutions.com/en/products/inline-viscometer",
    "https://www.sofraser.com/solutions/in-line-viscometer/",
    "https://www.marimex.de/en/inline-viscosimeter/viscoscope-va100",
    "https://www.marimex.de/en/branches-applications/inline-viscosimeter/chemical",
    "https://www.marimex.de/en/branches-applications/inline-viscosimeter/petrochemical",
    "https://www.marimex.de/en/branches-applications/inline-viscosimeter/food",
    "https://www.marimex.de/en/branches-applications/inline-viscosimeter/cosmetics-pharma",
    "https://westech-ind.com/product/l-vis-510/",
    "https://www.cambridgeviscosity.com/sensor-spcl372j",
    "https://intellistone-sci.com/inline-viscometer/",
    "https://www.marimex-america.com/technology-process-viscometer.php",
]))

BRAND_MAP = {
    "rheonics.com": "Rheonics",
    "hydramotion.com": "Hydramotion",
    "nelsontech.com": "Hydramotion",          # 经销商页归到品牌
    "anton-paar.com": "Anton Paar",
    "sofraser.com": "Sofraser",
    "marimex.de": "Marimex",
    "marimex-america.com": "Marimex",
    "brookfieldengineering.com": "Brookfield",
    "unchainedlabs.com": "Unchained Labs",
    "promix-solutions.com": "Promix",
    "westech-ind.com": "Westech",
    "cambridgeviscosity.com": "Cambridge Viscosity",
    "intellistone-sci.com": "IntelliStone",
}

PAGE_TYPE_PATHS = {
    "content":  ["/blog", "/news", "/application-notes", "/resources", "/knowledge"],
    "product":  ["/products", "/product"],
    "industry": ["/industries", "/markets", "/solutions", "/applications",
                 "/case-studies", "/branches"],
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_config_intel.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add config.py tests/test_config_intel.py
git commit -m "feat: merge competitor URLs, add brand map and page-type paths"
```

---

## Task 2: 特征词种子词典 `feature_dict.py`

**Files:**
- Create: `feature_dict.py`
- Test: `tests/test_feature_dict.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_feature_dict.py
import importlib.util, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import feature_dict as fd

def test_seed_dict_bilingual():
    assert fd.METRICS["dynamic viscosity"] == "动态粘度"
    assert fd.PRINCIPLES["non-newtonian"] == "非牛顿流体"

def test_all_terms_merges_metrics_and_principles():
    terms = fd.all_terms()
    assert ("shear rate", "剪切速率") in terms.items()
    assert ("arrhenius equation", "阿伦尼乌斯方程") in terms.items()

def test_merge_discovered_dedupes_and_keeps_seed_translation():
    discovered = {"dynamic viscosity": "WRONG", "thixotropy": "触变性"}
    merged = fd.merge_discovered(discovered)
    assert merged["dynamic viscosity"] == "动态粘度"   # 种子优先
    assert merged["thixotropy"] == "触变性"            # 新词补入
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_feature_dict.py -v`
Expected: FAIL（`ModuleNotFoundError: No module named 'feature_dict'`）

- [ ] **Step 3: Create feature_dict.py**

```python
"""双语特征词种子词典 + 合并工具。键为小写英文，值为中文译名。"""

METRICS = {
    "intrinsic viscosity": "特性粘度",
    "intrinsic viscosity number": "特性粘数",
    "dynamic viscosity": "动态粘度",
    "kinematic viscosity": "运动粘度",
    "shear rate": "剪切速率",
    "shear stress": "剪切力",
    "density": "密度",
    "viscosity index": "粘度指数",
}

PRINCIPLES = {
    "arrhenius equation": "阿伦尼乌斯方程",
    "newtonian fluid": "牛顿流体",
    "non-newtonian": "非牛顿流体",
    "shear thinning": "剪切变稀",
    "shear thickening": "剪切变稠",
    "pseudoplastic": "假塑性流体",
    "capillary rheology": "毛细管流变学",
    "thixotropy": "触变性",
}

def all_terms() -> dict:
    """合并 METRICS + PRINCIPLES（英文小写 → 中文）。"""
    return {**METRICS, **PRINCIPLES}

def merge_discovered(discovered: dict) -> dict:
    """合并 LLM 发现的新词；种子词典的中文译名优先，新词补入。"""
    merged = dict(discovered)
    merged.update(all_terms())   # 种子覆盖，确保译名权威
    return merged
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_feature_dict.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add feature_dict.py tests/test_feature_dict.py
git commit -m "feat: add bilingual feature-word seed dictionary"
```

---

## Task 3: 爬取升级 — 品牌与页面类型标注

**Files:**
- Modify: `01_crawl.py`（新增两个纯函数 + 在 scrape 处写入字段）
- Test: `tests/test_crawl_intel.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_crawl_intel.py
import importlib.util, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def load_crawl():
    spec = importlib.util.spec_from_file_location(
        "crawl", os.path.join(os.path.dirname(__file__), "..", "01_crawl.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def test_brand_for_url_maps_domain():
    c = load_crawl()
    assert c.brand_for_url("https://rheonics.com/products/srv/") == "Rheonics"
    assert c.brand_for_url("https://www.marimex-america.com/x") == "Marimex"

def test_brand_for_url_unknown_returns_domain():
    c = load_crawl()
    assert c.brand_for_url("https://unknown-vendor.io/p") == "unknown-vendor.io"

def test_classify_page_type():
    c = load_crawl()
    assert c.classify_page_type("https://x.com/products/abc") == "product"
    assert c.classify_page_type("https://x.com/blog/post-1") == "content"
    assert c.classify_page_type("https://x.com/industries/food") == "industry"
    assert c.classify_page_type("https://x.com/about") == "other"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_crawl_intel.py -v`
Expected: FAIL（`AttributeError: module 'crawl' has no attribute 'brand_for_url'`）

- [ ] **Step 3: 在 01_crawl.py 顶部 import 后新增函数**

```python
from urllib.parse import urlparse

def brand_for_url(url: str) -> str:
    host = urlparse(url).netloc.lower().lstrip("www.")
    for domain, brand in config.BRAND_MAP.items():
        if host == domain or host.endswith("." + domain):
            return brand
    return host

def classify_page_type(url: str) -> str:
    path = urlparse(url).path.lower()
    for ptype, prefixes in config.PAGE_TYPE_PATHS.items():
        if any(path.startswith(p) or p in path for p in prefixes):
            return ptype
    return "other"
```

并在 `crawl_site` 的 `articles.append({...})` 处加入两字段：

```python
articles.append({
    "url": url, "site": site_url, "title": title, "content": content,
    "brand": brand_for_url(url),
    "page_type": classify_page_type(url),
})
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_crawl_intel.py -v`
Expected: PASS

- [ ] **Step 5: 确认现有 crawl 测试未回归**

Run: `pytest tests/test_crawl.py -v`
Expected: PASS（仅新增字段，向后兼容）

- [ ] **Step 6: Commit**

```bash
git add 01_crawl.py tests/test_crawl_intel.py
git commit -m "feat: tag crawled pages with brand and page_type"
```

---

## Task 4: 实体抽取 `02b_entities.py` — 单页抽取函数

**Files:**
- Create: `02b_entities.py`
- Test: `tests/test_entities.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_entities.py
import importlib.util, os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from unittest.mock import MagicMock

def load_entities():
    spec = importlib.util.spec_from_file_location(
        "entities", os.path.join(os.path.dirname(__file__), "..", "02b_entities.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def _mock_client(payload: dict):
    client = MagicMock()
    client.chat.completions.create.return_value.choices[0].message.content = json.dumps(payload)
    return client

def test_extract_product_entity():
    e = load_entities()
    article = {"url": "u", "brand": "Rheonics", "page_type": "product",
               "title": "SRV", "content": "The SRV measures dynamic viscosity..."}
    client = _mock_client({"model": "SRV", "specs": {"viscosity": "0.5-50000 cP"},
                           "principle_type": "torsional resonance"})
    rec = e.extract_entity(client, article)
    assert rec["page_type"] == "product"
    assert rec["brand"] == "Rheonics"
    assert rec["model"] == "SRV"
    assert rec["url"] == "u"

def test_extract_industry_entity():
    e = load_entities()
    article = {"url": "u2", "brand": "Marimex", "page_type": "industry",
               "title": "Food", "content": "Used in food and dairy by ClientX..."}
    client = _mock_client({"industries": ["food"], "benchmark_clients": ["ClientX"],
                           "projects": ["dairy line monitoring"]})
    rec = e.extract_entity(client, article)
    assert rec["industries"] == ["food"]
    assert rec["benchmark_clients"] == ["ClientX"]

def test_extract_other_page_type_returns_none():
    e = load_entities()
    article = {"url": "u3", "brand": "X", "page_type": "other",
               "title": "About", "content": "..."}
    assert e.extract_entity(MagicMock(), article) is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_entities.py -v`
Expected: FAIL（`ModuleNotFoundError: No module named ...`）

- [ ] **Step 3: Create 02b_entities.py（抽取函数部分）**

```python
import json, os, sys, time
from openai import OpenAI
from tqdm import tqdm
import config
from utils import log_error

_PROMPTS = {
    "product": (
        "You extract structured product data for a viscometer competitor database. "
        "From the page content return JSON with keys: "
        '"model" (product model name/number, e.g. SRV, XL7; "" if none), '
        '"specs" (object of spec_name: value pairs found in text), '
        '"principle_type" (measurement principle, e.g. torsional vibration; "" if none). '
        "Extract ONLY from the provided text. Do not invent values. Leave fields empty if absent. "
        "Return only valid JSON."
    ),
    "industry": (
        "You extract market/industry data for a viscometer competitor database. "
        "Return JSON with keys: "
        '"industries" (list of target industries mentioned), '
        '"benchmark_clients" (list of named customer/company names), '
        '"projects" (list of concrete application cases/projects). '
        "Extract ONLY from the provided text. Do not invent names. Empty lists if absent. "
        "Return only valid JSON."
    ),
    "content": (
        "You extract article metadata for a viscometer competitor database. "
        "Return JSON with keys: "
        '"title" (article title), "body_text" (cleaned main body as plain text), '
        '"date" (publish date as found, "" if none), "tags" (list of topic tags/keywords). '
        "Extract ONLY from the provided text. Return only valid JSON."
    ),
}

def extract_entity(client: OpenAI, article: dict) -> dict | None:
    ptype = article.get("page_type")
    if ptype not in _PROMPTS:
        return None
    user_msg = (f"<title>{article.get('title','')}</title>\n"
                f"<content>{article.get('content','')[:6000]}</content>")
    resp = client.chat.completions.create(
        model=config.DEEPSEEK_MODEL,
        messages=[{"role": "system", "content": _PROMPTS[ptype]},
                  {"role": "user", "content": user_msg}],
        response_format={"type": "json_object"},
    )
    data = json.loads(resp.choices[0].message.content)
    data["url"] = article["url"]
    data["brand"] = article.get("brand", "")
    data["page_type"] = ptype
    return data
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_entities.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add 02b_entities.py tests/test_entities.py
git commit -m "feat: per-page LLM entity extraction (product/industry/content)"
```

---

## Task 5: 实体抽取 `02b_entities.py` — main 编排

**Files:**
- Modify: `02b_entities.py`（加 `main` + 入口）
- Test: `tests/test_entities.py`（加分组测试）

- [ ] **Step 1: Write the failing test**

```python
def test_group_entities_splits_by_type():
    e = load_entities()
    records = [
        {"page_type": "product", "model": "A"},
        {"page_type": "industry", "industries": ["food"]},
        {"page_type": "content", "title": "T"},
        {"page_type": "product", "model": "B"},
    ]
    grouped = e.group_entities(records)
    assert len(grouped["products"]) == 2
    assert len(grouped["industries"]) == 1
    assert len(grouped["content"]) == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_entities.py::test_group_entities_splits_by_type -v`
Expected: FAIL（`AttributeError: ... 'group_entities'`）

- [ ] **Step 3: 追加 group_entities + main**

```python
def group_entities(records: list) -> dict:
    grouped = {"products": [], "industries": [], "content": []}
    key = {"product": "products", "industry": "industries", "content": "content"}
    for r in records:
        bucket = key.get(r.get("page_type"))
        if bucket:
            grouped[bucket].append(r)
    return grouped

def main():
    input_path = os.path.join(config.DATA_DIR, "01_articles.json")
    if not os.path.exists(input_path):
        print("ERROR: Run 01_crawl.py first.")
        sys.exit(1)
    with open(input_path, encoding="utf-8") as f:
        articles = json.load(f)

    client = OpenAI(api_key=config.DEEPSEEK_API_KEY, base_url=config.DEEPSEEK_BASE_URL)
    records, skipped = [], 0
    for article in tqdm(articles, desc="Extracting entities"):
        if article.get("page_type") == "other":
            continue
        for attempt in range(3):
            try:
                rec = extract_entity(client, article)
                if rec:
                    records.append(rec)
                break
            except Exception as ex:
                if attempt == 2:
                    skipped += 1
                    log_error(article.get("url", "?"), str(ex))
                else:
                    time.sleep(5)

    grouped = group_entities(records)
    out_path = os.path.join(config.DATA_DIR, "entities.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(grouped, f, ensure_ascii=False, indent=2)
    print(f"\nEntities: {len(grouped['products'])} products, "
          f"{len(grouped['industries'])} industries, "
          f"{len(grouped['content'])} content ({skipped} skipped) → {out_path}")

if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_entities.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add 02b_entities.py tests/test_entities.py
git commit -m "feat: entities main orchestration and grouped output"
```

---

## Task 6: 分析 `03b_analyze.py` — 特征词正则扫描

**Files:**
- Create: `03b_analyze.py`
- Test: `tests/test_analyze.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_analyze.py
import importlib.util, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def load_analyze():
    spec = importlib.util.spec_from_file_location(
        "analyze", os.path.join(os.path.dirname(__file__), "..", "03b_analyze.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def test_scan_feature_words_counts_and_brands():
    a = load_analyze()
    terms = {"dynamic viscosity": "动态粘度", "shear rate": "剪切速率"}
    articles = [
        {"brand": "Rheonics", "content": "Dynamic viscosity and shear rate matter. Dynamic viscosity again."},
        {"brand": "Marimex", "content": "We measure shear rate inline."},
    ]
    result = a.scan_feature_words(articles, terms)
    dv = next(r for r in result if r["en"] == "dynamic viscosity")
    assert dv["count"] == 2
    assert dv["zh"] == "动态粘度"
    assert set(dv["brands"]) == {"Rheonics"}
    sr = next(r for r in result if r["en"] == "shear rate")
    assert set(sr["brands"]) == {"Rheonics", "Marimex"}

def test_scan_feature_words_sorted_desc_and_drops_zero():
    a = load_analyze()
    terms = {"density": "密度", "thixotropy": "触变性"}
    articles = [{"brand": "X", "content": "density density density"}]
    result = a.scan_feature_words(articles, terms)
    assert result[0]["en"] == "density"      # 频次降序
    assert all(r["en"] != "thixotropy" for r in result)   # 0 频次丢弃
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_analyze.py -v`
Expected: FAIL（`ModuleNotFoundError`）

- [ ] **Step 3: Create 03b_analyze.py（扫描部分）**

```python
import json, os, re, sys
import config
import feature_dict

def scan_feature_words(articles: list, terms: dict) -> list:
    """terms: {en_lower: zh}. 返回按 count 降序、丢弃 0 频次的列表。"""
    rows = []
    for en, zh in terms.items():
        pat = re.compile(r"\b" + re.escape(en) + r"\b", re.IGNORECASE)
        count, brands = 0, set()
        for art in articles:
            hits = len(pat.findall(art.get("content", "") or ""))
            if hits:
                count += hits
                if art.get("brand"):
                    brands.add(art["brand"])
        if count:
            rows.append({"en": en, "zh": zh, "count": count, "brands": sorted(brands)})
    rows.sort(key=lambda r: r["count"], reverse=True)
    return rows
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_analyze.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add 03b_analyze.py tests/test_analyze.py
git commit -m "feat: regex feature-word scan with counts and brand sets"
```

---

## Task 7: 分析 `03b_analyze.py` — 共现矩阵

**Files:**
- Modify: `03b_analyze.py`
- Test: `tests/test_analyze.py`

- [ ] **Step 1: Write the failing test**

```python
def test_cooccur_model_param_same_window():
    a = load_analyze()
    products = [{"brand": "Hydramotion", "model": "XL7",
                 "specs": {}, "url": "u",
                 "content": "The XL7 reports dynamic viscosity directly."}]
    params = {"dynamic viscosity": "动态粘度"}
    rows = a.cooccur_model_param(products, params, window=200)
    assert {"model": "XL7", "param": "dynamic viscosity", "count": 1} in rows

def test_cooccur_industry_principle_same_page():
    a = load_analyze()
    industries = [{"industries": ["petrochemical"],
                   "content": "In petrochemical use the Arrhenius equation applies."}]
    principles = {"arrhenius equation": "阿伦尼乌斯方程"}
    rows = a.cooccur_industry_principle(industries, principles)
    assert {"industry": "petrochemical", "principle": "arrhenius equation", "count": 1} in rows
```

注：`cooccur_model_param` 的 `content` 字段——product 实体记录本身不存正文，main 会在调用前把对应文章正文 join 进 `content` 键（见 Task 9 main）。测试直接传含 `content` 的记录即可。

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_analyze.py -k cooccur -v`
Expected: FAIL（`AttributeError`）

- [ ] **Step 3: 追加共现函数**

```python
def _windows(text: str, anchor: str, window: int):
    """生成 anchor 每次出现位置周围 ±window 的文本片段。"""
    low = text.lower()
    start = 0
    while True:
        i = low.find(anchor.lower(), start)
        if i == -1:
            break
        yield text[max(0, i - window): i + len(anchor) + window]
        start = i + len(anchor)

def cooccur_model_param(products: list, params: dict, window: int = 200) -> list:
    counts = {}
    for p in products:
        model = (p.get("model") or "").strip()
        if not model:
            continue
        text = p.get("content", "") or ""
        for seg in _windows(text, model, window):
            seg_low = seg.lower()
            for param in params:
                if param.lower() in seg_low:
                    counts[(model, param)] = counts.get((model, param), 0) + 1
    rows = [{"model": m, "param": pr, "count": c} for (m, pr), c in counts.items()]
    rows.sort(key=lambda r: r["count"], reverse=True)
    return rows

def cooccur_industry_principle(industries: list, principles: dict) -> list:
    counts = {}
    for rec in industries:
        text = (rec.get("content", "") or "").lower()
        for ind in rec.get("industries", []):
            for pr in principles:
                if pr.lower() in text:
                    counts[(ind, pr)] = counts.get((ind, pr), 0) + 1
    rows = [{"industry": i, "principle": p, "count": c} for (i, p), c in counts.items()]
    rows.sort(key=lambda r: r["count"], reverse=True)
    return rows

def cooccur_industry_model_case(industries: list) -> list:
    rows = []
    for rec in industries:
        for ind in rec.get("industries", []):
            for proj in rec.get("projects", []):
                rows.append({"industry": ind, "model": rec.get("brand", ""),
                             "case": proj, "count": 1})
    return rows
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_analyze.py -k cooccur -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add 03b_analyze.py tests/test_analyze.py
git commit -m "feat: co-occurrence matrices (model×param, industry×principle, industry×model×case)"
```

---

## Task 8: 分析 `03b_analyze.py` — LLM 特征词发现 + main

**Files:**
- Modify: `03b_analyze.py`
- Test: `tests/test_analyze.py`

- [ ] **Step 1: Write the failing test**

```python
import json
from unittest.mock import MagicMock

def test_discover_feature_words_parses_and_lowercases():
    a = load_analyze()
    client = MagicMock()
    client.chat.completions.create.return_value.choices[0].message.content = json.dumps(
        {"terms": [{"en": "Herschel-Bulkley model", "zh": "赫歇尔-巴尔克莱模型"},
                   {"en": "Thixotropy", "zh": "触变性"}]})
    out = a.discover_feature_words(client, ["some corpus text"])
    assert out["herschel-bulkley model"] == "赫歇尔-巴尔克莱模型"
    assert out["thixotropy"] == "触变性"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_analyze.py::test_discover_feature_words_parses_and_lowercases -v`
Expected: FAIL（`AttributeError`）

- [ ] **Step 3: 追加 discover_feature_words + build_brands + main**

```python
from openai import OpenAI
from utils import log_error

_DISCOVER_SYS = (
    "You are a rheology/viscometry domain expert. From the provided competitor "
    "website text, list domain-specific technical FEATURE TERMS that are viscosity "
    "metrics/parameters OR rheological principles/models/equations. "
    'Return JSON: {"terms": [{"en": "lowercase english term", "zh": "中文译名"}]}. '
    "Only real technical terms (e.g. shear thinning, Herschel-Bulkley model, "
    "yield stress). Exclude brand names, product models, generic words. "
    "Return only valid JSON."
)

def discover_feature_words(client: OpenAI, samples: list) -> dict:
    joined = "\n\n".join(samples)[:12000]
    resp = client.chat.completions.create(
        model=config.DEEPSEEK_MODEL,
        messages=[{"role": "system", "content": _DISCOVER_SYS},
                  {"role": "user", "content": f"<corpus>{joined}</corpus>"}],
        response_format={"type": "json_object"},
    )
    data = json.loads(resp.choices[0].message.content)
    out = {}
    for t in data.get("terms", []):
        en = (t.get("en") or "").strip().lower()
        zh = (t.get("zh") or "").strip()
        if en and zh:
            out[en] = zh
    return out

def build_brands(entities: dict) -> dict:
    brands = {}
    for p in entities.get("products", []):
        b = p.get("brand", "")
        brands.setdefault(b, {"models": [], "industries": [], "clients": []})
        if p.get("model"):
            brands[b]["models"].append(p["model"])
    for rec in entities.get("industries", []):
        b = rec.get("brand", "")
        brands.setdefault(b, {"models": [], "industries": [], "clients": []})
        brands[b]["industries"] += rec.get("industries", [])
        brands[b]["clients"] += rec.get("benchmark_clients", [])
    for b in brands:
        for k in ("models", "industries", "clients"):
            brands[b][k] = sorted(set(brands[b][k]))
    return brands

def _attach_content(records: list, articles_by_url: dict) -> list:
    """给实体记录补回原文 content，供共现窗口扫描。"""
    for r in records:
        r["content"] = articles_by_url.get(r.get("url"), {}).get("content", "")
    return records

def main():
    ent_path = os.path.join(config.DATA_DIR, "entities.json")
    art_path = os.path.join(config.DATA_DIR, "01_articles.json")
    if not os.path.exists(ent_path):
        print("ERROR: Run 02b_entities.py first.")
        sys.exit(1)
    with open(ent_path, encoding="utf-8") as f:
        entities = json.load(f)
    with open(art_path, encoding="utf-8") as f:
        articles = json.load(f)
    articles_by_url = {a["url"]: a for a in articles}

    client = OpenAI(api_key=config.DEEPSEEK_API_KEY, base_url=config.DEEPSEEK_BASE_URL)

    # 1) 特征词：种子 + LLM 发现
    samples = [a.get("content", "")[:1500] for a in articles[:20]]
    try:
        discovered = discover_feature_words(client, samples)
    except Exception as ex:
        log_error("discover_feature_words", str(ex))
        discovered = {}
    terms = feature_dict.merge_discovered(discovered)

    feature_words = scan_feature_words(articles, terms)

    # 2) 共现：补回 content 后扫描
    products = _attach_content(entities.get("products", []), articles_by_url)
    industries = _attach_content(entities.get("industries", []), articles_by_url)
    params = {**feature_dict.METRICS}
    principles = {**feature_dict.PRINCIPLES}

    matrix = {
        "brands": build_brands(entities),
        "feature_words": feature_words,
        "cooccurrence": {
            "model_x_param": cooccur_model_param(products, params),
            "industry_x_principle": cooccur_industry_principle(industries, principles),
            "industry_x_model_x_case": cooccur_industry_model_case(industries),
        },
    }
    out_path = os.path.join(config.DATA_DIR, "competitor_matrix.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(matrix, f, ensure_ascii=False, indent=2)
    print(f"\nMatrix: {len(feature_words)} feature words, "
          f"{len(matrix['brands'])} brands → {out_path}")

if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_analyze.py -v`
Expected: PASS（全部分析测试）

- [ ] **Step 5: Commit**

```bash
git add 03b_analyze.py tests/test_analyze.py
git commit -m "feat: LLM feature-word discovery and competitor_matrix.json assembly"
```

---

## Task 9: 报告 `06_report.py`

**Files:**
- Create: `06_report.py`
- Modify: `requirements.txt`（加 `python-docx>=1.1.0`）
- Test: `tests/test_report.py`

- [ ] **Step 1: 安装依赖并登记**

Run: `pip install "python-docx>=1.1.0"`
然后在 `requirements.txt` 末尾追加一行：`python-docx>=1.1.0`

- [ ] **Step 2: Write the failing test**

```python
# tests/test_report.py
import importlib.util, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def load_report():
    spec = importlib.util.spec_from_file_location(
        "report", os.path.join(os.path.dirname(__file__), "..", "06_report.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

SAMPLE_MATRIX = {
    "brands": {"Rheonics": {"models": ["SRV"], "industries": ["food"], "clients": ["ClientX"]}},
    "feature_words": [{"en": "dynamic viscosity", "zh": "动态粘度", "count": 5, "brands": ["Rheonics"]}],
    "cooccurrence": {
        "model_x_param": [{"model": "SRV", "param": "dynamic viscosity", "count": 3}],
        "industry_x_principle": [{"industry": "food", "principle": "non-newtonian", "count": 2}],
        "industry_x_model_x_case": [{"industry": "food", "model": "Rheonics", "case": "dairy line", "count": 1}],
    },
}
SAMPLE_ENTITIES = {
    "products": [{"brand": "Rheonics", "model": "SRV", "specs": {"viscosity": "0.5-50000 cP"},
                  "principle_type": "torsional resonance"}],
    "industries": [{"brand": "Rheonics", "industries": ["food"],
                    "benchmark_clients": ["ClientX"], "projects": ["dairy line"]}],
    "content": [],
}

def test_build_brand_doc_has_three_sections(tmp_path):
    r = load_report()
    doc = r.build_brand_doc("Rheonics", SAMPLE_MATRIX, SAMPLE_ENTITIES)
    headings = [p.text for p in doc.paragraphs if p.style.name.startswith("Heading")]
    assert any("型号与技术参数" in h for h in headings)
    assert any("应用行业与标杆" in h for h in headings)
    assert any("技术原理与高频术语" in h for h in headings)

def test_build_industry_doc_runs(tmp_path):
    r = load_report()
    doc = r.build_industry_doc("food", SAMPLE_MATRIX, SAMPLE_ENTITIES)
    assert len(doc.paragraphs) > 0
    assert len(doc.tables) >= 1
```

- [ ] **Step 3: Run test to verify it fails**

Run: `pytest tests/test_report.py -v`
Expected: FAIL（`ModuleNotFoundError: No module named 'report'`）

- [ ] **Step 4: Create 06_report.py**

```python
import json, os, sys
from docx import Document
import config

def _add_kv_table(doc, headers: list, rows: list):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Light Grid Accent 1"
    for i, h in enumerate(headers):
        table.rows[0].cells[i].text = h
    for row in rows:
        cells = table.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = str(val)
    return table

def _section_products(doc, products: list):
    doc.add_heading("一、竞品型号与技术参数总览", level=1)
    rows = []
    for p in products:
        specs = "; ".join(f"{k}: {v}" for k, v in (p.get("specs") or {}).items())
        rows.append([p.get("model", "—"), specs or "—", p.get("principle_type", "—")])
    if rows:
        _add_kv_table(doc, ["型号 Model", "核心参数 Specs", "工作原理 Principle"], rows)
    else:
        doc.add_paragraph("（无产品数据）")

def _section_industries(doc, industries: list):
    doc.add_heading("二、主流应用行业与标杆项目剖析", level=1)
    for rec in industries:
        doc.add_heading(", ".join(rec.get("industries", [])) or "（未分类行业）", level=2)
        doc.add_paragraph("标杆客户: " + (", ".join(rec.get("benchmark_clients", [])) or "—"))
        doc.add_paragraph("落地案例: " + (", ".join(rec.get("projects", [])) or "—"))

def _section_features(doc, feature_words: list, cooccur: dict):
    doc.add_heading("三、核心技术原理与高频术语库", level=1)
    rows = [[w["en"], w["zh"], w["count"]] for w in feature_words]
    if rows:
        _add_kv_table(doc, ["术语 EN", "中文", "频次"], rows)
    doc.add_heading("高频共现词组", level=2)
    for c in cooccur.get("industry_x_principle", [])[:15]:
        doc.add_paragraph(f"{c['industry']} ↔ {c['principle']} (×{c['count']})", style="List Bullet")

def build_brand_doc(brand: str, matrix: dict, entities: dict) -> "Document":
    doc = Document()
    doc.add_heading(f"竞品资料库 · {brand}", level=0)
    products = [p for p in entities.get("products", []) if p.get("brand") == brand]
    industries = [r for r in entities.get("industries", []) if r.get("brand") == brand]
    fw = [w for w in matrix.get("feature_words", []) if brand in w.get("brands", [])]
    _section_products(doc, products)
    _section_industries(doc, industries)
    _section_features(doc, fw, matrix.get("cooccurrence", {}))
    return doc

def build_industry_doc(industry: str, matrix: dict, entities: dict) -> "Document":
    doc = Document()
    doc.add_heading(f"行业资料库 · {industry}", level=0)
    products = entities.get("products", [])
    industries = [r for r in entities.get("industries", []) if industry in r.get("industries", [])]
    _section_products(doc, products)
    _section_industries(doc, industries)
    _section_features(doc, matrix.get("feature_words", []), matrix.get("cooccurrence", {}))
    return doc

def main():
    mpath = os.path.join(config.DATA_DIR, "competitor_matrix.json")
    epath = os.path.join(config.DATA_DIR, "entities.json")
    if not (os.path.exists(mpath) and os.path.exists(epath)):
        print("ERROR: Run 03b_analyze.py first.")
        sys.exit(1)
    with open(mpath, encoding="utf-8") as f:
        matrix = json.load(f)
    with open(epath, encoding="utf-8") as f:
        entities = json.load(f)

    by_brand = os.path.join("reports", "by_brand")
    by_industry = os.path.join("reports", "by_industry")
    os.makedirs(by_brand, exist_ok=True)
    os.makedirs(by_industry, exist_ok=True)

    def _safe(name): return "".join(c if c.isalnum() or c in " -_" else "_" for c in name).strip()

    for brand in sorted(matrix.get("brands", {})):
        if not brand:
            continue
        doc = build_brand_doc(brand, matrix, entities)
        doc.save(os.path.join(by_brand, f"{_safe(brand)}.docx"))

    all_inds = sorted({i for r in entities.get("industries", []) for i in r.get("industries", [])})
    for ind in all_inds:
        doc = build_industry_doc(ind, matrix, entities)
        doc.save(os.path.join(by_industry, f"{_safe(ind)}.docx"))

    print(f"Reports → {by_brand}/ ({len(matrix.get('brands', {}))} brands), "
          f"{by_industry}/ ({len(all_inds)} industries)")

if __name__ == "__main__":
    main()
```

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest tests/test_report.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add 06_report.py requirements.txt tests/test_report.py
git commit -m "feat: Word competitor dossiers by brand and industry"
```

---

## Task 10: `04_generate.py` 接入竞品情报

**Files:**
- Modify: `04_generate.py`
- Test: `tests/test_generate_intel.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_generate_intel.py
import importlib.util, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def load_generate():
    spec = importlib.util.spec_from_file_location(
        "generate", os.path.join(os.path.dirname(__file__), "..", "04_generate.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def test_build_competitor_intel_summarizes_matrix():
    g = load_generate()
    matrix = {
        "feature_words": [{"en": "dynamic viscosity", "zh": "动态粘度", "count": 9, "brands": ["Rheonics"]}],
        "cooccurrence": {"industry_x_principle": [{"industry": "food", "principle": "non-newtonian", "count": 4}]},
        "brands": {},
    }
    text = g.build_competitor_intel(matrix)
    assert "dynamic viscosity" in text
    assert "food" in text
    assert "competitor intelligence" in text.lower()

def test_build_competitor_intel_empty_returns_empty_string():
    g = load_generate()
    assert g.build_competitor_intel({}) == ""
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_generate_intel.py -v`
Expected: FAIL（`AttributeError: ... 'build_competitor_intel'`）

- [ ] **Step 3: 在 04_generate.py 加载块后追加函数**

在文件顶部（`KEYWORD_ENRICHED` 加载之后）插入：

```python
_MATRIX_PATH = os.path.join(config.DATA_DIR, "competitor_matrix.json")
COMPETITOR_MATRIX: dict = {}
if os.path.exists(_MATRIX_PATH):
    with open(_MATRIX_PATH, encoding="utf-8") as _f:
        COMPETITOR_MATRIX = json.load(_f)

def build_competitor_intel(matrix: dict) -> str:
    if not matrix:
        return ""
    fw = matrix.get("feature_words", [])[:20]
    terms = ", ".join(f"{w['en']} ({w['zh']})" for w in fw)
    pairs = matrix.get("cooccurrence", {}).get("industry_x_principle", [])[:10]
    pair_lines = "; ".join(f"{p['industry']}→{p['principle']}" for p in pairs)
    return (
        "COMPETITOR INTELLIGENCE (reference only — for topic/terminology guidance. "
        "These are competitor-derived signals, NOT IntelliStone product claims; "
        "never present them as our own specifications):\n"
        f"- High-frequency technical terms: {terms}\n"
        f"- Industry↔principle associations: {pair_lines}\n"
    )
```

并把 `SYSTEM_MSG` 拼接竞品情报段。找到 `SYSTEM_MSG = (` 定义结束的位置，在其后追加：

```python
_COMPETITOR_INTEL = build_competitor_intel(COMPETITOR_MATRIX)
if _COMPETITOR_INTEL:
    SYSTEM_MSG = SYSTEM_MSG + "\n\n" + _COMPETITOR_INTEL
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_generate_intel.py -v`
Expected: PASS

- [ ] **Step 5: 确认现有 generate 测试未回归**

Run: `pytest tests/test_generate.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add 04_generate.py tests/test_generate_intel.py
git commit -m "feat: inject competitor intelligence into blog generation prompt"
```

---

## Task 11: `run_pipeline.py` 编排新阶段

**Files:**
- Modify: `run_pipeline.py`

- [ ] **Step 1: 在 STEP_OUTPUTS 增加新阶段输出**

找到 `STEP_OUTPUTS = {...}`，加入：

```python
    "02b": BASE_DIR / "data" / "entities.json",
    "03b": BASE_DIR / "data" / "competitor_matrix.json",
```

- [ ] **Step 2: 在 Step 03 之后、Step 04 之前插入情报轨道**

在 `# ── Step 03: Categorize ──` 段之后插入：

```python
    # ── Step 02b: Entity extraction ───────────────────────────────────────────
    print("\n── Step 02b: Entity extraction ─────────────────────────────────")
    cached_02b = STEP_OUTPUTS["02b"].exists() and not args.force
    if not run_step("02b_entities.py", "02b", args.force):
        sys.exit(1)
    step_log.append(f"Step 02b (entities): {'skipped (cached)' if cached_02b else 're-run'}")

    # ── Step 03b: Co-occurrence analysis ──────────────────────────────────────
    print("\n── Step 03b: Co-occurrence analysis ────────────────────────────")
    cached_03b = STEP_OUTPUTS["03b"].exists() and not args.force
    if not run_step("03b_analyze.py", "03b", args.force):
        sys.exit(1)
    step_log.append(f"Step 03b (analyze): {'skipped (cached)' if cached_03b else 're-run'}")
```

- [ ] **Step 3: 在最终 Report 段之后追加 Word 报告生成**

在 `write_report(results, step_log)` 调用之前插入：

```python
    # ── Step 06: Word competitor dossiers ─────────────────────────────────────
    print("\n── Step 06: Competitor dossiers (Word) ─────────────────────────")
    if STEP_OUTPUTS["03b"].exists():
        run_step("06_report.py", "06", force=True)
        step_log.append("Step 06 (dossiers): generated → reports/")
    else:
        step_log.append("Step 06 (dossiers): skipped (no matrix)")
```

（`run_step` 对 `"06"` 无 STEP_OUTPUTS 条目，`force=True` 会直接运行——符合预期。）

- [ ] **Step 4: 冒烟测试编排（缓存路径，不触发真实 API）**

Run: `python -c "import ast; ast.parse(open('run_pipeline.py').read()); print('syntax ok')"`
Expected: `syntax ok`

- [ ] **Step 5: Commit**

```bash
git add run_pipeline.py
git commit -m "feat: orchestrate entity/analysis/report stages in run_pipeline"
```

---

## Task 12: 全量回归 + README 更新

**Files:**
- Modify: `README.md`

- [ ] **Step 1: 跑全部测试**

Run: `pytest tests/ -v`
Expected: 全部 PASS（含现有 test_crawl/test_extract/test_generate 未回归）

- [ ] **Step 2: 更新 README 流水线说明**

在 README 的运行步骤表中，于 `03_categorize.py` 与 `04_generate.py` 之间补充情报轨道说明：

```markdown
python 02b_entities.py   # Extract 4 entity types (product/industry/content)
python 03b_analyze.py    # Co-occurrence matrix + bilingual feature words → competitor_matrix.json
python 06_report.py      # Word competitor dossiers → reports/by_brand, reports/by_industry
```

并在 Output Files 表加入 `data/entities.json`、`data/competitor_matrix.json`、`reports/*.docx`。

- [ ] **Step 3: Commit**

```bash
git add README.md
git commit -m "docs: document competitor intelligence track in README"
```

---

## Self-Review 结果

- **Spec 覆盖**：4 实体抓取(Task 3-5) / 特征词种子+发现(Task 2,6,8) / 共现矩阵(Task 7) / competitor_matrix.json(Task 8) / Word 双维报告(Task 9) / 04 集成(Task 10) / 编排(Task 11) —— 全覆盖。
- **占位符**：无 TBD/TODO，每步含真实代码与命令。
- **类型一致性**：`scan_feature_words`/`cooccur_*`/`build_brands`/`build_*_doc` 签名贯穿一致；`competitor_matrix.json` schema 与 spec 4.3 一致；实体记录 `content` 字段由 `_attach_content` 在 main 中补回，测试与实现约定吻合。

## 已知衔接点（实现时注意）

- product 实体记录本身不含 `content`；共现扫描依赖 `_attach_content` 用 `url` 从 `01_articles.json` 补回正文。若 crawl 输出缺 `url` 对应项，则该记录共现计为 0（不报错）。
- `06_report.py` 在 `run_pipeline` 中 step_key 用 `"06"`（无缓存条目，每次 force 运行）。
