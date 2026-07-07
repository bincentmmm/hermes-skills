# 竞品情报抽取与分析重构 — 设计文档

**日期**: 2026-06-04
**范围**: 在现有 `seo-pipeline` 上「改造融合」，新增一条竞品情报轨道：深度结构化抓取 4 类实体 → 交叉共现分析 → 导出 Word 对手资料库 + `competitor_matrix.json` 供 `04_generate.py` 使用。

## 1. 目标

从竞品粘度计网站深度抓取产品、应用、行业与技术原理数据，做交叉关联与词频分析，找出高频核心特征词，最终：

1. 输出结构化「对手资料库」Word 文档（按品牌 + 按行业两套）。
2. 输出 `data/competitor_matrix.json` 作为中间数据，喂给 `04_generate.py` 自动生成高专业度英文博客。

## 2. 决策摘要（已与用户确认）

| 决策点 | 选择 |
|---|---|
| 新旧流程关系 | 改造融合（扩展现有阶段，复用 Firecrawl / DeepSeek / DataForSEO） |
| 实体 1-3 抽取方式 | LLM 为主（DeepSeek，固定 JSON schema + 防幻觉约束） |
| 报告格式 | 仅 Word (.docx)，python-docx |
| 报告分组 | 按品牌 + 按行业，两套都出 |
| 交叉分析深度 | 频次矩阵 + 排序（无图、无 PMI/TF-IDF 加权） |
| 特征词语言 | 中英双语词典 |
| 特征词来源 | 种子词典 + LLM 自动发现（活词库，不写死） |
| 爬取策略 | 种子 URL + 域名路径发现 |
| 竞品 URL 列表 | 新 18 个与现有 5 个合并去重 |
| 整体方案 | 方案 A：并行情报轨道，现有关键词/博客流程不动 |

## 3. 整体数据流

```
01_crawl.py (升级)
  ├─ 种子: config.COMPETITOR_URLS (新18 + 旧5 合并去重)
  ├─ 每个域名做路径发现 (/blog /products /industries ...) + 直接抓取深层种子URL
  └─→ data/01_articles.json   每条新增 brand + page_type 字段
        │
        ├──────────────[现有关键词轨道, 不动]──────────────┐
        │  02_extract → 02.5_enrich → 03_categorize        │
        │                                                   ▼
        └──[新情报轨道]──┐                          04_generate.py (改造)
                         ▼                          读 competitor_matrix.json
              02b_entities.py (LLM按page_type抽4类实体)      作为额外prompt上下文
                         │                                  → blogs/
                         ▼
              data/entities.json
                         │
                         ▼
              03b_analyze.py (共现频次矩阵 + 双语特征词:种子+LLM发现)
                         │
                         ▼
              data/competitor_matrix.json
                         │
                         ▼
              06_report.py (python-docx)
                         └─→ reports/by_brand/*.docx
                             reports/by_industry/*.docx
```

新增文件：`feature_dict.py`、`02b_entities.py`、`03b_analyze.py`、`06_report.py`、`reports/` 目录。
`run_pipeline.py` 增加新轨道编排与缓存跳过逻辑。

## 4. 阶段设计

### 4.1 爬取升级（`01_crawl.py`）

**种子合并**：`config.COMPETITOR_URLS` 改为下列合并去重后的列表：

新增 18 个：
```
www.hydramotion.com
https://sys.nelsontech.com/hydramotion-inline-viscometers/
https://www.brookfieldengineering.com/products/viscometers/in-line-process-viscometers
https://www.unchainedlabs.com/honeybun/
https://rheonics.com/
https://rheonics.com/products/srv/
https://www.promix-solutions.com/en/products/inline-viscometer
https://www.sofraser.com/solutions/in-line-viscometer/
https://www.marimex.de/en/inline-viscosimeter/viscoscope-va100
https://www.marimex.de/en/branches-applications/inline-viscosimeter/chemical
https://www.marimex.de/en/branches-applications/inline-viscosimeter/petrochemical
https://www.marimex.de/en/branches-applications/inline-viscosimeter/food
https://www.marimex.de/en/branches-applications/inline-viscosimeter/cosmetics-pharma
https://westech-ind.com/product/l-vis-510/
https://www.cambridgeviscosity.com/sensor-spcl372j
https://intellistone-sci.com/inline-viscometer/
https://www.marimex-america.com/technology-process-viscometer.php
```
现有 5 个保留：`rheonics.com`、`hydramotion.com/en`、`anton-paar.com/us-en/`、`sofraser.com`、`marimex.de/en`。

**抓取策略（种子 + 路径发现）**：
1. 从所有种子 URL 提取域名集合。
2. 对每个域名 `map_url` 发现 URL，按路径前缀分桶：
   - **content**：`/blog`、`/news`、`/application-notes`、`/resources`、`/knowledge`
   - **product**：`/products`、`/product`
   - **industry**：`/industries`、`/markets`、`/solutions`、`/applications`、`/case-studies`、`/branches`
   - 不匹配任何前缀 → `other`
3. 列出的深层种子 URL 直接加入抓取队列，确保不漏。
4. 沿用 `is_viscometer_related` 过滤无关页。

**输出字段（向后兼容，仅新增）**：每条记录加 `brand`（域名→品牌映射，放 `config.BRAND_MAP`）、`page_type`（content/product/industry/other）。`url/site/title/content` 保留。现有 `02_extract.py` 不受影响。

### 4.2 实体抽取（`02b_entities.py`）

读 `01_articles.json`，按 `page_type` 选用不同 LLM prompt，固定 JSON schema：

```jsonc
// Entity 1 — content
{ "url","brand","page_type":"content", "title","body_text","date","tags":[...] }

// Entity 2 — product
{ "url","brand","page_type":"product", "model","brand_name","specs":{...},"principle_type" }

// Entity 3 — industry
{ "url","brand","page_type":"industry", "industries":[...],"benchmark_clients":[...],"projects":[...] }
```

防幻觉约束：prompt 明确「只能从正文抽取，缺失字段留空，不得编造型号/客户名」；沿用 3 次重试 + `response_format=json_object`。
输出 `data/entities.json`（按 entity 类型分三个数组）。Entity 4 不在此处做。

### 4.3 分析（`03b_analyze.py`）

**特征词库（种子 + LLM 自动发现）**：
- 种子层：`feature_dict.py` 的 `METRICS` / `PRINCIPLES` 双语词典作为保底基线。
- 自动发现层：对抓取语料采样高频段落，调用 DeepSeek 抽取领域技术特征词（粘度指标、流变原理/公式），自动补中文译名，与种子词典合并去重 → 活词库。
- 合并后统一正则扫描全部页面正文，记录每词：出现总频次、出现品牌集合、出现页面 URL。

`feature_dict.py` 种子示例：
```python
METRICS = {
  "intrinsic viscosity": "特性粘度",
  "dynamic viscosity": "动态粘度",
  "kinematic viscosity": "运动粘度",
  "shear rate": "剪切速率",
  "density": "密度",
}
PRINCIPLES = {
  "arrhenius equation": "阿伦尼乌斯方程",
  "non-newtonian": "非牛顿流体",
  "newtonian fluid": "牛顿流体",
  "shear thinning": "剪切变稀",
  "shear thickening": "剪切变稠",
  "pseudoplastic": "假塑性流体",
  "capillary rheology": "毛细管流变学",
}
```

**共现频次矩阵**（频次 + 排序，无图）：
- `model × param`：型号 ↔ 粘度参数，同段落（200 字窗口）共现计数。
- `industry × principle`：行业 ↔ 原理/公式，同页共现计数。
- `industry × model × case`：行业-型号-案例三元组计数。
- **黄金特征词排序**：全网频次降序，过滤停用词，输出 top-N。

**输出 `data/competitor_matrix.json`**：
```jsonc
{
  "brands": { "Rheonics": { "models":[...],"industries":[...],"clients":[...] }, ... },
  "feature_words": [ { "en","zh","count","brands":[...] }, ... ],   // 已排序
  "cooccurrence": {
    "model_x_param":        [ { "model","param","count" }, ... ],
    "industry_x_principle": [ { "industry","principle","count" }, ... ],
    "industry_x_model_x_case":[ { "industry","model","case","count" }, ... ]
  }
}
```

### 4.4 报告（`06_report.py`，python-docx）

读 `competitor_matrix.json` + `entities.json`，生成两套 Word：
- `reports/by_brand/<Brand>.docx` —— 每品牌一份
- `reports/by_industry/<Industry>.docx` —— 每行业一份

每份统一三段结构：
1. 竞品型号与技术参数总览（表格：型号 / 核心参数 / 工作原理）
2. 主流应用行业与标杆项目剖析（行业、标杆客户、落地案例）
3. 核心技术原理与高频术语库（双语特征词表 EN/中文/频次 + 相关共现 top 词组）

用 python-docx 标题样式 + 表格，纯依赖、可二次编辑。

### 4.5 `04_generate.py` 集成

启动时若 `data/competitor_matrix.json` 存在，加载拼成 `COMPETITOR_INTEL` 段注入 system prompt，提供「竞品高频术语 + 行业-原理映射」作为写作背景。明确标注「竞品情报，仅作选题/术语参考，不得作为自家产品声明」，与自家 `product_specs.json` 严格区分。其余生成逻辑、防幻觉约束不动。

## 5. 错误处理 / 测试 / 依赖

- **依赖**：`requirements.txt` 加 `python-docx>=1.1.0`。特征词纯正则，不引入 spaCy（YAGNI）。
- **错误处理**：沿用 `utils.log_error` + 3 次重试；单页实体抽取失败跳过不中断。
- **缓存**：`run_pipeline.py` 给新阶段加 `STEP_OUTPUTS` 条目，输出存在即跳过，`--force` 重跑。
- **测试**（`tests/`）：特征词正则匹配、共现计数、page_type 分类、品牌映射、docx 生成（验不抛错 + 段落/表格数，不验排版）。

## 6. 非目标（YAGNI）

- 不做拓扑图/热力图可视化（仅频次矩阵 + 排序）。
- 不引入 PMI/TF-IDF 加权。
- 不引入 spaCy 等重型 NLP。
- 不重写现有关键词/博客流程（`02_extract`/`02.5`/`03`/`05` 保持原样）。
- 不做 PDF 输出。
