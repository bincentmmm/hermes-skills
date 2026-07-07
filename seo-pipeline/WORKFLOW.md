# SEO Pipeline — Workflow Documentation

> Last updated: 2026-05-29  
> Status: pipeline operational; 13 blogs generated; factcheck routing live

---

## 一、整体架构图

```
┌─────────────────────────────────────────────────────────────────────┐
│  竞品网站 ×5  (rheonics / hydramotion / anton-paar / sofraser / marimex)
└──────────────────────┬──────────────────────────────────────────────┘
                       │ Firecrawl API (scrape)
                       ▼
              ┌─────────────────┐
              │  01_crawl.py    │──► data/01_articles.json   (131 篇文章)
              └────────┬────────┘
                       │ DeepSeek API (keyword extraction)
                       ▼
              ┌─────────────────┐
              │  02_extract.py  │──► data/02_keywords.json   (131 条, 943 unique kws)
              └────────┬────────┘    data/02_keywords.xlsx   (Excel 备份)
                       │ DataForSEO API (search volume)
                       ▼
              ┌─────────────────┐
              │ 02_5_enrich.py  │──► data/02_keywords_enriched.json  (940 kws)
              └────────┬────────┘
                       │ (可选, 独立运行)
                       ▼
              ┌──────────────────────┐
              │ keyword_analysis.py  │──► keyword_analysis.md  (战略报告)
              └──────────────────────┘
                       │
                       │ DeepSeek API (categorization)
                       ▼
              ┌─────────────────────┐
              │  03_categorize.py   │──► data/03_categories.json  (11 分类)
              └──────────┬──────────┘
                         │ product_specs.json (产品参数唯一可信源)
                         │ 02_keywords_enriched.json (关键词评分)
                         │ DeepSeek API (blog generation)
                         ▼
              ┌─────────────────┐
              │  04_generate.py │──► blogs/*.md           (markdown 文件)
              └────────┬────────┘    data/04_blogs.json   (JSON 存档, 累加)
                       │
                       │ factcheck (HTTP 验证 + 参数校验)
                       ▼
              ┌─────────────────────┐
              │  run_pipeline.py    │──► blogs/ready/*.md       (通过审查)
              │  (factcheck 阶段)   │    blogs/drafts/*.md      (待人工复核)
              └──────────┬──────────┘    pipeline_report.md     (每次运行报告)
                         │ QQ SMTP
                         ▼
              ┌─────────────────┐
              │   05_send.py    │──► QQ 邮件 (HTML 格式)
              └─────────────────┘

  辅助文件:
  config.py          所有 API Key / SMTP 配置
  utils.py           retry 装饰器 + log_error()
  product_specs.json 产品参数唯一可信源
  run_pipeline.py    一键串联 01→02→2.5→03→04 + factcheck
```

---

## 二、每个脚本干什么

### `01_crawl.py`
| 项目 | 内容 |
|------|------|
| **输入** | 无文件输入；从 `config.COMPETITOR_URLS`（5 个竞品站）爬取 |
| **环境变量** | `FIRECRAWL_API_KEY` |
| **核心逻辑** | 对每个竞品站调用 Firecrawl `map_url` 发现链接，过滤含粘度计关键词的 URL，逐个 `scrape_url` 抓取正文 markdown（>500 字符才保留）。每站最多抓 100 篇。 |
| **输出** | `data/01_articles.json` |
| **API / 成本** | Firecrawl — 按抓取页数计费，当前爬取 131 篇，具体价格见 Firecrawl 控制台 |
| **CLI 参数** | `--test`（1 站限速模式）；`http://...`（覆盖为单站） |
| **交互提示** | 末尾询问 "Continue to keyword extraction? [y/n]"（`run_pipeline.py` 中通过 stdin 管道 `"n\n"` 跳过） |

---

### `02_extract.py`
| 项目 | 内容 |
|------|------|
| **输入** | `data/01_articles.json` |
| **环境变量** | `DEEPSEEK_API_KEY` |
| **核心逻辑** | 对每篇文章调用 DeepSeek，提取 10 个 SEO 关键词（含 intent 标注）及 3 句摘要。每篇重试 3 次，失败跳过。 |
| **输出** | `data/02_keywords.json`、`data/02_keywords.xlsx` |
| **API / 成本** | DeepSeek Chat API — 按 token 计费；每篇文章截取前 3000 字符 |
| **CLI 参数** | 无 |
| **交互提示** | 末尾询问 "Continue to categorization?" |

---

### `02_5_enrich.py`  *(Stage 2.5 — 可选)*
| 项目 | 内容 |
|------|------|
| **输入** | `data/02_keywords.json` |
| **环境变量** | `DATAFORSEO_LOGIN`、`DATAFORSEO_PASSWORD`（config.py 中已有默认值） |
| **核心逻辑** | 从 02_keywords.json 提取 943 个唯一关键词，过滤含特殊字符的 3 个，对剩余 940 个以 700/批调用 DataForSEO Google Ads Search Volume live 接口，获取 `search_volume / cpc / competition / competition_index`。运行前显示成本估算并要求确认。 |
| **输出** | `data/02_keywords_enriched.json`（940 条） |
| **API / 成本** | DataForSEO Google Ads Search Volume — **$0.075/次 API 调用**（每次最多 700 词），940 词共 2 次调用 = **$0.15 总成本** |
| **CLI 参数** | `--yes` / `-y`（跳过交互确认，直接执行） |
| **交互提示** | 显示"预计花费 $X，余额 $Y，继续吗？[y/n]"（`--yes` 可跳过） |

---

### `keyword_analysis.py`  *(独立分析工具)*
| 项目 | 内容 |
|------|------|
| **输入** | `data/02_keywords_enriched.json`、`data/03_categories.json` |
| **环境变量** | 无 |
| **核心逻辑** | 对 940 个关键词进行规则分类（商业意图 × 相关度），生成 Top50 表格、过滤规则建议、11 个分类的 SV/CPC 统计、Top10 金矿词及优先分类推荐。 |
| **输出** | `keyword_analysis.md` |
| **API / 成本** | 无 API 调用，纯本地计算 |
| **CLI 参数** | 无 |

---

### `03_categorize.py`
| 项目 | 内容 |
|------|------|
| **输入** | `data/02_keywords.json` |
| **环境变量** | `DEEPSEEK_API_KEY` |
| **核心逻辑** | 将 943 个唯一关键词一次性发给 DeepSeek，要求分组为 5-10 个 SEO 主题分类，最多重试 3 次。 |
| **输出** | `data/03_categories.json` |
| **API / 成本** | DeepSeek Chat API — 单次调用，token 量约 943 词 × 平均 3 词长度 |
| **CLI 参数** | 无 |
| **交互提示** | 末尾询问 "Continue to blog generation?" |

---

### `04_generate.py`
| 项目 | 内容 |
|------|------|
| **输入** | `data/03_categories.json`（分类+关键词）；`product_specs.json`（产品参数，启动时加载）；`data/02_keywords_enriched.json`（可选，关键词评分） |
| **环境变量** | `DEEPSEEK_API_KEY` |
| **核心逻辑** | 对每个分类，先按 `SV↓ / competition_index↑` 评分对关键词排序，取前 15 个注入 prompt；调用 DeepSeek 生成 JSON 格式博客（title/meta/slug/keywords_used/body）；写入 `blogs/<slug>.md` 并追加到 `04_blogs.json`。System prompt 包含 PRODUCT KNOWLEDGE + HARD CONSTRAINTS（来自 product_specs.json）+ 引用规则 + 风格规则。 |
| **输出** | `blogs/<slug>.md`（每篇独立 markdown）；`data/04_blogs.json`（JSON 累加存档） |
| **API / 成本** | DeepSeek Chat API — 每篇约 2-4K tokens 输入 + 1-2K tokens 输出 |
| **CLI 参数** | `--category "名称"`（只生成某分类）；`--count N`（限制篇数，默认 `config.BLOGS_PER_BATCH=10`）；`--skip "A,B"`（跳过某些分类） |
| **交互提示** | 末尾询问 "Send to email? [y/n]" |

---

### `run_pipeline.py`  *(一键全流程)*
| 项目 | 内容 |
|------|------|
| **输入** | 依次调用 01/02/2.5/03/04；读取 `product_specs.json`（factcheck 用） |
| **环境变量** | 继承自各子脚本 |
| **核心逻辑** | ① 01/02/03 有缓存文件则跳过（`--force` 强制重跑）；② 2.5 步骤以 interactive 模式运行（stdin 透传给用户）；③ 记录 04 运行前后 `blogs/` 目录差集，只对新文件 factcheck；④ factcheck 包含：产品参数分档校验 + URL UUID 检测 + HTTP 200 验证（8 线程并发）；⑤ 按结果路由到 `blogs/ready/` 或 `blogs/drafts/`；⑥ 输出 `pipeline_report.md`。 |
| **输出** | `blogs/ready/*.md`、`blogs/drafts/*.md`、`pipeline_report.md` |
| **API / 成本** | 间接调用 DeepSeek（via 04）+ DataForSEO（via 2.5，有确认步骤） |
| **CLI 参数** | `--force`（重跑 01/02/2.5/03）；`--count N`；`--category "名称"`；`--skip-enrich`（跳过 2.5） |

---

### `05_send.py`
| 项目 | 内容 |
|------|------|
| **输入** | `data/04_blogs.json`（全部累计博客） |
| **环境变量** | `QQ_EMAIL_USER`、`QQ_EMAIL_PASSWORD`（QQ 授权码，非登录密码）、`QQ_EMAIL_TO` |
| **核心逻辑** | 将 04_blogs.json 中所有博客构建为 HTML 邮件，通过 QQ SMTP SSL（smtp.qq.com:465）发送。 |
| **输出** | QQ 邮件（无本地文件写出） |
| **API / 成本** | QQ SMTP — 免费 |
| **CLI 参数** | 无 |

---

### `config.py`
所有配置的单一入口。凭证优先读环境变量，fallback 到硬编码默认值（⚠️ 见第七节）。

| 变量 | 默认值 | 来源 |
|------|--------|------|
| `DEEPSEEK_API_KEY` | `"sk-..."` | env `DEEPSEEK_API_KEY` |
| `FIRECRAWL_API_KEY` | `""` | env `FIRECRAWL_API_KEY` |
| `DATAFORSEO_LOGIN` | `"vincent.li@intellistone.org"` | env `DATAFORSEO_LOGIN` |
| `DATAFORSEO_PASSWORD` | `"d88a511a477096f2"` | env `DATAFORSEO_PASSWORD` |
| `EMAIL_USER` | `"xxx@qq.com"` | env `QQ_EMAIL_USER` |
| `EMAIL_PASSWORD` | `""` | env `QQ_EMAIL_PASSWORD` |
| `EMAIL_TO` | `"xxx@qq.com"` | env `QQ_EMAIL_TO` |
| `BLOGS_PER_BATCH` | `10` | 硬编码 |
| `DATA_DIR` | `"data"` | 硬编码（相对路径） |

---

## 三、数据文件清单

### `data/01_articles.json`
```
类型: list[dict]，131 条
字段:
  url      string   文章原始 URL
  site     string   来源竞品站域名
  title    string   页面标题
  content  string   markdown 正文（通常 2K-15K 字符）
```

### `data/02_keywords.json`
```
类型: list[dict]，131 条（每篇文章一条）
字段:
  url       string       文章 URL
  site      string       来源站
  title     string       文章标题
  summary   string       3 句摘要（DeepSeek 生成）
  keywords  list[dict]   每篇 10 个关键词
    └── keyword  string  关键词文本
    └── intent   string  informational | commercial | transactional
当前 unique keywords: 943
```

### `data/02_keywords.xlsx`
```
Excel 版关键词表，列: Article Title / Source Site / Keyword / Search Intent
用于人工审查，内容与 02_keywords.json 相同
```

### `data/02_keywords_enriched.json`
```
类型: dict，940 个 key（部分特殊字符词被过滤）
key: 关键词文本（lowercase）
value:
  search_volume     int | null    月均搜索量（202 个有值，其余 null）
  cpc               float | null  平均单次点击成本（USD）
  competition       string        "LOW" | "MEDIUM" | "HIGH"（DataForSEO 返回字符串）
  competition_index int | null    0-100 竞争指数（0=低，100=极高）
```
> ⚠️ `competition` 是字符串，不是浮点数；代码中排序评分使用 `competition_index`（数字），不受影响。

### `data/03_categories.json`
```
类型: dict，11 个分类
key:  分类名称（string）
value: list[string]，该分类包含的关键词

当前 11 个分类及关键词数:
  Industrial Process Control          53
  Food and Beverage                   68
  Oil and Gas                         68
  Chemical and Polymer                53
  Cosmetics and Personal Care         24
  Paints, Coatings, and Inks          39
  Ceramics, Glaze, and Construction   15
  Semiconductor and Electronics       14
  Wastewater and Water Treatment      17
  Machining and Metalworking          12
  Viscometer Technology & Cert.      251
```

### `data/04_blogs.json`
```
类型: list[dict]，13 条（累加，每次运行追加）
字段:
  title           string    博客标题
  meta_description string   SEO 描述（150-160 字符）
  keywords_used   list      实际使用的 6-10 个关键词
  body            string    markdown 正文（含 JSON-LD schema 注释）
  category        string    来源分类
注意: slug 字段由 save_markdown() 写入 md 文件，但 04_blogs.json 中可能缺失
```

---

## 四、外部依赖

### Firecrawl
- **用途**: 竞品网站 URL 发现 + 页面正文抓取
- **凭证**: `FIRECRAWL_API_KEY` 环境变量（config.py 默认值为空）
- **成本**: 按抓取页数；当前爬取 131 篇，具体价格见账户控制台
- **限速**: `map_url` 重试 3 次（SSL 重置场景）

### DeepSeek Chat API
- **用途**: 关键词提取（02）、关键词分类（03）、博客生成（04）
- **凭证**: `DEEPSEEK_API_KEY` 环境变量；config.py 默认值为占位符 `"sk-..."`（运行前必须设置）
- **Base URL**: `https://api.deepseek.com`
- **模型**: `deepseek-chat`（config.DEEPSEEK_MODEL）
- **成本估算**:
  - 02_extract: ~131 篇 × ~1K tokens ≈ 130K tokens 输入
  - 03_categorize: ~1 次调用，约 5K tokens
  - 04_generate: ~每篇 3-5K tokens 输入 + 2K tokens 输出
- **OpenAI SDK 兼容**: 使用 `openai.OpenAI(base_url=...)` 调用，无需专用 SDK

### DataForSEO Google Ads API
- **用途**: 关键词搜索量 / CPC / 竞争度查询（02_5_enrich.py）
- **认证**: HTTP Basic Auth（非 Bearer Token）
- **凭证**: `DATAFORSEO_LOGIN` / `DATAFORSEO_PASSWORD`（⚠️ 已硬编码在 config.py，见第七节）
- **账户类型**: Pay-as-you-go（无预充值余额，按调用计费）
- **成本**: $0.075/次 API 调用；940 词 2 批 = **$0.15**
- **速率限制**: Google Ads search volume live — 12 次/分钟

### QQ SMTP
- **用途**: 发送 HTML 格式博客邮件（05_send.py）
- **凭证**: `QQ_EMAIL_USER` / `QQ_EMAIL_PASSWORD`（QQ 授权码，非登录密码）+ `QQ_EMAIL_TO`
- **服务器**: `smtp.qq.com:465`（SSL）
- **成本**: 免费

---

## 五、关键设计决策（已落地）

### 1. `product_specs.json` 作为产品参数唯一可信源
- **文件**: `product_specs.json`（项目根目录）
- `04_generate.py` 启动时读取，动态构建 PRODUCT KNOWLEDGE 文本注入 system prompt
- **禁止** 从 PDF 手册提取或推断参数
- 包含 `GLOBAL_RULES` 数组和温度/压力 `WARNING` 字段，全部写入 prompt 的 HARD CONSTRAINTS 块

### 2. 温度/压力分档约束（HARD CONSTRAINTS）
- 标准: -50°C 至 150°C，最高 2.5 MPa（PM3/PM6/PMX/XTD 通用）
- 高温/高压选项: 至 400°C，至 6.4 MPa（PM3/PM6/PMX/XTD 可选）
- 极限: 400°C+，至 40 MPa（**仅 PMX**）
- factcheck 用正则验证：`40 MPa`/`400 bar` 必须在 ±200 字符内出现 `PMX`；`400°C` 必须出现 `high`/`option`/`PMX`/`tier`/`extreme`

### 3. 关键词按 SV/竞争度评分排序
- 公式: `score = search_volume / (competition_index + 1)`
- 仅在 `02_keywords_enriched.json` 存在时生效；否则保持 03_categories.json 原始顺序
- 每个分类取前 15 个关键词注入 prompt

### 4. Factcheck → ready/drafts 路由
- 三类检查: ① 产品参数分档违规；② UUID 风格 URL（疑似捏造链接）；③ HTTP 不可达（非 200）
- 任一触发 → 文件移入 `blogs/drafts/`，等待人工审核
- 全部通过 → 文件移入 `blogs/ready/`
- 并发检查: `ThreadPoolExecutor(max_workers=8)`

### 5. 引用来源规则（写入 SYSTEM_MSG）
- **允许**: 政府机构、ISO/IEC/ASTM 标准组织、行业协会（EHEDG/3-A/API/ASME）、全球知名制造商官方出版物
- **禁止**: AI 生成市场报告网站（statsmarketresearch/grandviewresearch/marketsandmarkets 等）、内容农场、任何竞品粘度计厂商网站
- **规则**: 无法确认真实 URL 的统计数据必须省略，改为定性描述

### 6. 风格黑名单（Forbidden Phrases）
写入 SYSTEM_MSG STYLE RULES：
`robust / cutting-edge / game-changer / seamlessly / leverage（动词）/ delve / revolutionize / it's important to note / in today's landscape / harness the power / embark`

### 7. 博客结构模板（USER_TEMPLATE 固定要求）
每篇博客必须包含：H1 标题、2-3 句引言、Key Takeaways 引用块、4-5 个 H2 章节（60-70% 问句格式）、PM3/PM6/PMX 对比表、FAQ（3-4 问，H3 格式）、带 CTA 的结尾、Sources 章节、JSON-LD schema（BlogPosting + FAQPage）

---

## 六、目前的运行方式

### 一键全跑（推荐）
```bash
export DEEPSEEK_API_KEY="sk-..."
python run_pipeline.py
# 01/02/03 有缓存自动跳过；2.5 步骤会交互询问成本确认
```

### 常用场景

```bash
# 只生成某一分类的 1 篇（测试/验证用）
python run_pipeline.py --category "Oil and Gas" --count 1

# 强制重跑所有上游步骤（竞品网站更新后）
python run_pipeline.py --force

# 跳过关键词增强直接生成（enriched 已存在时也可以）
python run_pipeline.py --skip-enrich

# 单独重跑关键词增强
python 02_5_enrich.py --yes

# 单独生成关键词分析报告
python keyword_analysis.py

# 单独发送邮件
python 05_send.py
```

### 当前博客状态

| 位置 | 数量 | 说明 |
|------|------|------|
| `blogs/*.md`（根目录） | 12 篇 | 早期生成，未经 factcheck 路由 |
| `blogs/drafts/` | 1 篇 | factcheck 标红（比对表中 40 MPa 触发了正则） |
| `blogs/ready/` | 0 篇 | 尚无博客通过 factcheck 全部检查 |
| `data/04_blogs.json` | 13 条 | 历史累计 JSON 存档 |

> `blogs/` 根目录的 12 篇是 factcheck 路由机制上线前生成的，处于"未分类"状态，不应直接发布。

---

## 七、已知问题 / 待办 / 风险

### 🐛 Bug / 不一致

**B1. `blogs/` 根目录 12 篇博客处于灰色地带**  
- 这些博客在 `run_pipeline.py` factcheck 路由机制上线前生成，既不在 `ready/` 也不在 `drafts/`
- `run_pipeline.py` 的 factcheck 只处理"本次新生成"的文件（before/after diff），这 12 篇永远不会被自动路由
- **风险**: `05_send.py` 读取 `data/04_blogs.json`（含全部 13 条），会把未 factchecked 的博客一并发送

**B2. `05_send.py` 完全忽略 ready/drafts 路由**  
- `05_send.py` 从 `data/04_blogs.json` 读取，不区分 ready/drafts
- factcheck 路由机制的初衷（"标红的不进发布"）对 05_send.py 无效
- **修复方向**: 05_send.py 改为读取 `blogs/ready/` 目录下的 md 文件，而非 04_blogs.json

**B3. `data/04_blogs.json` 只累加不去重**  
- 每次运行 04_generate.py 都追加到 04_blogs.json，没有检查重复 slug
- 重复运行同一分类会产生重复条目

**B4. `04_blogs.json` 条目可能缺少 `slug` 字段**  
- `generate_blog()` 返回的 dict 有 slug，但 `save_markdown()` 写入 md 时使用；`04_blogs.json` 中 slug 是否完整未验证（从现有 keys 来看未见 slug）

**B5. 产品参数 factcheck 正则对表格行有误触发**  
- 当"40 MPa"出现在 Markdown 表格的 PMX 列时，"PMX"在表头（>200 字符之外），触发误报
- 当前 drafts/ 中的那篇博客就是这个原因被标红

**B6. `keyword_analysis.py` 分析叙述是硬编码的**  
- Section 3 的观察文字（如"Oil and Gas CPC 最高"）是根据当前数据快照手写的
- 数据更新后叙述可能失效，但不会报错

**B7. `requirements.txt` 缺少 `requests`**  
- `run_pipeline.py` 和 `02_5_enrich.py` 都用了 `requests`，但 requirements.txt 未列出
- 已安装则不影响运行；新环境 `pip install -r requirements.txt` 后会报错

### ⚠️ 风险

**R1. DataForSEO 凭证硬编码在 config.py**  
- `DATAFORSEO_LOGIN` 和 `DATAFORSEO_PASSWORD` 以明文写在 config.py，且已提交 git
- **建议**: 移入 `.env` 文件并加入 `.gitignore`，或改为纯环境变量（删除 config.py 中的默认值）

**R2. `config.DATA_DIR = "data"` 是相对路径**  
- 如果从非项目根目录运行脚本（除 `run_pipeline.py` 会 `os.chdir(BASE_DIR)` 外），其他脚本会在错误目录创建/读取文件
- `run_pipeline.py` 已用 `os.chdir(BASE_DIR)` 解决；单独运行 01-05 时需在项目根目录执行

**R3. `product_specs.json` 规格可能过时**  
- 产品参数如变化（新型号、温压范围调整），需手动更新 product_specs.json
- 没有版本校验机制

**R4. DeepSeek API Key 以占位符 `"sk-..."` 提交**  
- 真实 Key 通过环境变量注入，但 config.py 中的占位符意味着忘设环境变量时静默失败（API 调用会返回 401）

**R5. `03_categorize.py` 每次运行分类结果不稳定**  
- DeepSeek 每次对 943 词的分类结果可能有轻微差异（分类数量、关键词归属）
- `--force` 重跑 03 可能导致分类结构变化，影响已有博客的分类一致性

**R6. `competition` 字段类型和代码注释不一致**  
- DataForSEO 实际返回字符串（"LOW"/"MEDIUM"/"HIGH"）
- `02_5_enrich.py` 的 docstring 写的是 "float 0-1 or None"，实际是字符串
- `04_generate.py` 的评分用 `competition_index`（数字），功能正确但文档误导

### 📋 推荐下一步

1. **立即**: 将 DataForSEO 凭证移出 config.py，改为纯环境变量
2. **立即**: 在 requirements.txt 补上 `requests`
3. **近期**: 修复 `05_send.py`，使其只读取 `blogs/ready/` 而非 `04_blogs.json`
4. **近期**: 对 `blogs/` 根目录的 12 篇存量博客补跑 factcheck（可写一个独立脚本）
5. **近期**: 修复 factcheck 的表格行误触发（扩展 PMX 查找窗口，或对表格行单独处理）
6. **中期**: 给 `04_blogs.json` 追加前先去重（按 slug）
7. **长期**: 用 `.env` 文件统一管理所有凭证，`.gitignore` 排除

---

## 八、文件清单

```
seo-pipeline/
│
├── 核心脚本（按执行顺序）
│   ├── 01_crawl.py          竞品网站爬取 → 01_articles.json
│   ├── 02_extract.py        关键词提取 → 02_keywords.json / .xlsx
│   ├── 02_5_enrich.py       关键词搜索量增强 → 02_keywords_enriched.json  [可选]
│   ├── 03_categorize.py     关键词分类 → 03_categories.json
│   ├── 04_generate.py       博客生成 → blogs/*.md + 04_blogs.json
│   └── 05_send.py           邮件发送（QQ SMTP）
│
├── 编排 & 分析
│   ├── run_pipeline.py      一键全流程 + factcheck + ready/drafts 路由
│   └── keyword_analysis.py  关键词战略分析报告生成器
│
├── 配置
│   ├── config.py            所有 API Key / SMTP / 模型配置
│   ├── product_specs.json   ⭐ 产品参数唯一可信源（HARD CONSTRAINTS 来源）
│   ├── utils.py             retry 装饰器 + log_error()
│   └── requirements.txt     Python 依赖（⚠️ 缺 requests）
│
├── 数据（运行时生成，不提交 git）
│   ├── data/
│   │   ├── 01_articles.json          131 篇竞品文章
│   │   ├── 02_keywords.json          131 条，943 unique kws
│   │   ├── 02_keywords.xlsx          关键词 Excel（人工审查用）
│   │   ├── 02_keywords_enriched.json 940 kws + SV/CPC/CI
│   │   ├── 03_categories.json        11 分类
│   │   ├── 04_blogs.json             13 条博客 JSON 累计存档
│   │   ├── crawl_run.log             爬取日志
│   │   └── errors.log                所有步骤的错误记录
│
├── 博客输出
│   ├── blogs/
│   │   ├── *.md (12 篇)              早期生成，未 factcheck 路由 ⚠️
│   │   ├── ready/                    通过 factcheck 的博客（当前 0 篇）
│   │   └── drafts/                   待人工审核（当前 1 篇）
│
├── 报告
│   ├── pipeline_report.md            最近一次 run_pipeline 的 factcheck 报告
│   └── keyword_analysis.md           关键词战略分析报告
│
├── 文档
│   ├── WORKFLOW.md                   ← 本文件
│   └── README.md                     原始项目说明（已部分过时）
│
└── 测试
    └── tests/
        ├── test_crawl.py
        ├── test_extract.py
        ├── test_categorize.py
        ├── test_generate.py
        ├── test_send.py
        └── test_utils.py
```

---

*由 Claude Code 根据项目实际代码自动梳理生成。如有变更请同步更新本文件。*
