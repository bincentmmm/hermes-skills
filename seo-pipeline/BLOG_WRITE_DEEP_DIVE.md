# Blog-Write Skill 深度调研报告

> 调研时间：2026-06-03  
> 调研范围：~/.agents/skills/blog* 全部 30 个 skill 目录  
> 调研方式：读取 SKILL.md 主文件 + 6 个核心子 skill + delivery contract  
> 结论：仅调研，未调用、未修改任何代码

---

## 一、整体定位

### 设计目标

blog-write 系列（正式名 `claude-blog`，版本 v1.9.1）是一个专为 **双重优化** 设计的博客引擎：

1. **Google 排名优化**：针对 2025 年 12 月核心算法更新、E-E-A-T（经验/专业/权威/信任）信号
2. **AI 引用优化**（GEO/AEO）：让 ChatGPT、Perplexity、Claude、Gemini、Copilot 在回答时引用该博客

设计理念来自 FLOW 框架（github.com/AgriciDaniel/flow，CC BY 4.0），核心原则是：每篇博客必须同时赢得"人类读者"和"AI 系统的提取"。

### 30 个子 skill 的功能分组

| 分组 | Sub-skill | 作用 |
|------|-----------|------|
| **写作/创作核心** | blog-write | 从零写新文章（Phase 0-7 完整流程） |
| | blog-rewrite | 优化已有文章（AI 检测 + 反 AI 模式） |
| | blog-outline | SERP 分析驱动的文章骨架（轻量级） |
| | blog-brief | 完整内容简报（含竞品分析 + 图片建议） |
| | blog-chart | 内联 SVG 数据可视化（内部调用，非用户命令） |
| **研究/情报** | blog-factcheck | 统计数据与引用源核实 |
| | blog-discourse | 过去 30 天真实社区讨论研究（无 API） |
| | blog-notebooklm | 查询 Google NotebookLM 获取一手资料 |
| | blog-google | Google API 集成（PSI/CrUX/GSC/GA4/NLP/YouTube） |
| | blog-analyze | 100 分制质量审计 |
| **SEO/技术** | blog-seo-check | 写后 SEO 验证清单 |
| | blog-schema | JSON-LD 结构化数据生成（7 种 schema 类型） |
| | blog-geo | AI 引用就绪度审计（0-100 GEO 评分） |
| | blog-audit | 全站博客健康评估（并行子 agent） |
| | blog-cannibalization | 关键词蚕食检测 |
| **策略/规划** | blog-strategy | 定位 + 主题集群 + 内容思路 |
| | blog-calendar | 编辑日历（含内容衰减检测） |
| | blog-cluster | 主题集群规划 + 执行（hub-and-spoke） |
| | blog-flow | FLOW 框架提示（find/optimize/win/sync） |
| | blog-taxonomy | CMS 标签/分类管理 |
| **品牌/语气** | blog-brand | 生成 BRAND.md + VOICE.md（跨 skill 持久化）|
| | blog-persona | 写作 persona JSON 管理（NNGroup 框架） |
| **再利用/分发** | blog-repurpose | 跨平台内容改写（社媒/邮件/YouTube/Reddit） |
| | blog-audio | Gemini TTS 音频叙述（30 种声音） |
| | blog-image | AI 图片生成与编辑（需 Gemini MCP） |
| **多语言** | blog-multilingual | 一键国际化（写作+翻译+本地化+hreflang） |
| | blog-translate | SEO 优化翻译（保留格式） |
| | blog-localize | 文化深度本地化（德/法/西/日/自定义） |
| | blog-locale-audit | 多语言内容 QA（完整性/hreflang/一致性） |
| **编排器** | blog（主 skill） | 解析命令，路由到对应子 skill |

### Phase 分解：写一篇博客的完整步骤

blog-write 把一篇博客拆成 **9 个 Phase**（含 2 个中间环节）：

| Phase | 名称 | 核心工作 |
|-------|------|---------|
| 0 | Surface Targeting | 确定文章目标面（有机搜索/AI Overviews/AI 引用/社区），决定结构和引用密度 |
| 1 | Topic Understanding | 澄清受众、主关键词、字数、平台格式 |
| 1.5 | Template Selection | 从 12 个模板中自动匹配（how-to/listicle/comparison/pillar 等），加载对应结构 |
| 2 | Research | 产出：8-12 个统计数据、封面图、3-5 张内联图、2-4 个数据可视化计划、2-3 个 YouTube 视频 |
| 3 | Outline Generation | 按模板生成含答案首段提示、chart 建议、内链标记的骨架，**呈现给用户审批** |
| 4 | Chart Generation | 对研究阶段识别的 chart-worthy 数据调用 blog-chart 生成内联 SVG |
| 5 | Content Writing | 按 14 条子规则写全文（frontmatter/TL:DR/answer-first/信息增益标记/引用 capsule/内链区/FAQ 等）|
| 6 | Quality Check | 19 项 checklist：结构 9 项 + 新元素验证 5 项 + AI 自然性 5 项 |
| 6.5 | Delivery Contract | **五道关卡**自动执行（详见第二节），最多迭代 3 次 |
| 7 | Delivery | 所有 gate 通过后，附 scorecard + preview PNG 截图交付 |

---

## 二、五道质量关卡（Five Gates）的真实运作

### 关卡内容

| Gate | 名称 | 检查什么 |
|------|------|---------|
| **1. Capability Discovery** | 能力发现 | 检查必要工具/agent 是否可用：图片生成路径（Banana MCP/Gemini/stock API）、blog-reviewer agent、Python 依赖（patchright/weasyprint）、BRAND.md 等项目根文件 |
| **2. Format Completeness** | 格式完整性 | 四个产物必须全部存在：`slug.md` + `slug.html` + `slug.pdf` + `hero.png`（1200×630） |
| **3. Visual Verification** | 视觉验证 | 用 patchright（Chromium 无头浏览器）在 375/768/1280px 三个视口渲染 HTML：检查 SVG 边界溢出、暗模式颜色切换、console 错误、JSON-LD 有效性 |
| **4. Content Review** | 内容审查（阻塞性） | blog-reviewer agent 跑 100 分制评分：≥90/100 且 P0 问题为零才通过；同时检测 AI 语言模式（TTR < 0.4 或 AI 套话 > 3 个即阻塞） |
| **5. Asset + Link Integrity** | 资源与链接完整性 | 所有 `<img>` 可解析（本地文件 + HTTP 200）、所有 `<a>` 返回 200、JSON-LD wordCount 与实际正文差 < 5%、canonical 链接规范 |

### 执行顺序

**顺序执行**，不并行。第一个 gate 失败即停止，触发迭代循环。

### 失败处理

```
Gate 失败 → 捕获诊断（哪个 gate / 哪个检查 / 截图） 
         → 构建针对性 iteration prompt 
         → 重新从 Gate 1 开始全部执行
```

| Gate 失败原因 | Iteration 策略 |
|-------------|---------------|
| Gate 2 产物缺失 | 修复 .md 源文件，重跑 `blog_render.py` |
| Gate 3 SVG 溢出/暗模式失败 | 调整布局（缩小 SVG 内区、换行长标签），重渲染 |
| Gate 4 分数 < 90 | 重派 blog-writer agent，附 reviewer 报告，指定修最低分类别 |
| Gate 4 P0 问题 | 针对该具体 P0 重派（如：`this stat on line 34 is fabricated`） |
| Gate 5 404 | 指示移除或替换失效 URL |

### 最大迭代次数

**3 次**。第 3 次仍失败则 **STOP**，展示每个残余问题的诊断、部分草稿、最新 reviewer 报告，并附 "Manual fix required"。不再自动重试。

可通过 `--no-strict` flag 或 frontmatter 的 `bypass: true` 强行绕过（有明显警告日志，不建议发布前使用）。

---

## 三、它依赖的 Claude Code 内置能力

### 用到的工具

| 工具 | 用途 |
|------|------|
| **WebSearch** | SERP 分析、统计数据查找、图片搜索（Pixabay/Unsplash/Pexels/YouTube） |
| **WebFetch** | 读取 SERP 前 2-3 名的具体标题结构；blog-factcheck 核实数据来源页 |
| **Read / Write** | 读写 .md 文件、项目根上下文（BRAND.md/VOICE.md/DISCOURSE.md） |
| **Bash** | 运行 Python 脚本：`blog_preflight.py`、`blog_render.py`、`generate_hero.py`、`load_untrusted_root.py`、`lint_prose.py` |
| **Task（子 agent）** | 产生 blog-researcher / blog-writer / blog-seo / blog-reviewer / blog-translator 5 个专属 agent |
| **Glob / Grep** | blog-seo-check 扫描项目内现有博客验证双向内链 |

### 脱离 Claude Code 环境后的能力变化

| 能力 | 在 Claude Code 中 | 裸用 Anthropic API |
|------|------------------|--------------------|
| WebSearch | ✅ 内置工具 | ❌ 丢失（需手动提供 SERP 数据） |
| WebFetch | ✅ 内置工具 | ❌ 丢失（factcheck 无法自动核实） |
| 多 agent 并行（Task） | ✅ 内置 | ❌ 丢失（需自己实现 orchestration） |
| Bash 脚本执行 | ✅ 内置 | ❌ 丢失（gate 2/3/5 的 Python 脚本无法运行） |
| 内容生成（写作） | ✅ | ✅ 保留（只需 API 调用） |
| 规则遵从（BRAND.md/VOICE.md） | ✅ | ✅ 可手动注入 prompt |
| Skill 路由系统 | ✅ Claude Code 专属 | ❌ 需手动实现调度 |
| patchright 视觉验证 | ✅ 通过 Bash | ❌ 需单独安装配置 |

**结论**：blog-write 的核心竞争力（多 agent 协作、实时 SERP 研究、视觉验证、自动迭代）全部依赖 Claude Code 环境。裸 API 只能保留"写作提示词本身"。

---

## 四、硬约束机制

### 事实约束

1. **FLOW 证据三元组**（在起草阶段强制，非审计事后检查）：
   - 每个公开统计数据必须包含：① 年份锚（正文中写 "In 2026,"，不能只在括号里）、② 发布方 + 文件标题（不能只写品牌名）、③ URL + 检索日期（在文末 Sources 区）
2. **来源分级**：Tier 1（一手研究）→ Tier 2（主流出版物）→ Tier 3（行业权威来源），拒绝 Tier 4-5（内容农场、联盟营销站点）
3. **数字零容忍**：fabricated statistics 是硬规则，Gate 4 的 P0 问题可独立阻塞发布（哪怕总分 95 分）

### 来源规则

写在 `skills/blog/references/quality-scoring.md` 和 `references/editorial-heuristics.md` 中，通过 blog-reviewer agent 执行。来源白名单概念通过分级实现，黑名单包含："内容农场"、"联盟营销站"、"SEO blog（自引）"。

### 约束写在哪里

- **Prompt 级别**：blog-write/SKILL.md 中内联规则（每 H2 必须以统计数据开头、段落 40-80 词等）
- **代码级别**：`scripts/lint_prose.py`（AI 套话扫描）、`scripts/blog_preflight.py`（gate 执行）、`agents/blog-reviewer.md`（P0/评分矩阵）
- **持久化文件级别**：BRAND.md / VOICE.md / DISCOURSE.md（跨会话、跨 skill 共享）

---

## 五、产出博客的标准结构

### 默认输出结构

```
[YAML Frontmatter]
  title / description / coverImage / ogImage / date / lastUpdated / author / tags

# H1 标题（含主关键词的问句形式）

[引言 100-150 词：Hook 统计数据 + 问题陈述 + 读者收益]

> **Key Takeaways**
> - [核心发现 + 统计来源] × 3-5 条，共 40-60 词，自成体系

[封面图]

## H2（问句，答案首段 40-60 词含统计数据）
[Image]
[内容 + Citation Capsule（40-60 词可引用段）]
[INTERNAL-LINK 标记]
[CHART SVG]

## H2 × 4-6 个

[CTA]

## FAQ（3-5 问答，每答含统计数据）

## Conclusion（100-150 词 + CTA + 内链）

## Sources（URL + 检索日期）

<!-- JSON-LD @graph schema -->
```

**交付产物**：.md + .html + .pdf + hero.png（1200×630）+ review.md + preflight-report.json + preview/*.png

### 可配置项

| 配置项 | 配置方式 | 可选值 |
|--------|---------|--------|
| 目标字数 | 用户输入 / 模板默认 | 800-4000 词 |
| 内容模板 | 自动检测或指定 | 12 种（how-to/listicle/pillar-page 等） |
| 语气/语体 | blog-persona JSON / VOICE.md | 正式 ↔ 随意，幽默 ↔ 严肃（0.0-1.0 滑块）|
| 目标受众 | BRAND.md | 自由定义 |
| 禁用词 | BRAND.md + blog-persona | 自定义黑名单 |
| 代词立场 | VOICE.md | 第一/二/三人称 |
| 平台格式 | 自动检测 | MDX / Hugo / Jekyll / WordPress / Ghost / Astro / 11ty / Gatsby / HTML |
| 目标语言 | blog-multilingual --languages | 任意语言代码 |
| 人物 persona | blog-persona | NNGroup 框架结构化 JSON |

---

## 六、与现有 04_generate.py 的本质区别

| 维度 | 04_generate.py（现在） | blog-write 系列 |
|------|----------------------|----------------|
| **写作流程** | 单次 API call，一个 system prompt 包含所有约束 | 9 个 Phase，5 个专属 agent 协作（researcher/writer/seo/reviewer/translator） |
| **是否联网** | 否，纯本地生成 | 是，WebSearch（SERP/图片）+ WebFetch（source 核实）|
| **事实核查** | regex 参数检查 + HTTP URL 可达性检测 | blog-factcheck：WebFetch 抓取引用页，逐数值匹配，0.0-1.0 置信评分 |
| **来源引用** | 无外部来源（靠 product_specs.json + 模型知识）| 强制 FLOW 证据三元组：年份锚 + 发布方+文件名 + URL+日期 |
| **风格控制** | product_specs.json 参数约束（规格不越级）| BRAND.md + VOICE.md + blog-persona（受众/定位/禁词/语气/句长）|
| **迭代次数** | 0（一次生成，无 review 环节） | 最多 3 次自动迭代（gate 失败后重写） |
| **自定义约束** | product_specs.json（YAML 结构）| BRAND.md（Markdown，自然语言） + persona JSON |
| **视觉产出** | 无图片/图表 | Pixabay/Unsplash 封面图 + SVG 图表（2-4 个）+ YouTube 嵌入 + hero.png |
| **Schema** | 简单 BlogPosting + FAQPage JSON-LD（手工写） | 完整 @graph（7 种 schema 类型，含 ImageObject/VideoObject/BreadcrumbList）|
| **SEO 检查** | 无（靠 prompt 约束） | blog-seo-check：12 类检测，pass/fail 报告 |
| **维护成本** | 低（1 个 Python 文件 + 1 个 JSON）| 高（30 个 skill + 21 个 reference 文件 + 5 个 Python 脚本 + 5 个 agent）|
| **单篇耗时** | 约 15-20 秒（纯生成）| 估计 5-20 分钟（含联网研究、多 agent、视觉渲染）|
| **单篇成本** | DeepSeek：约 $0.001-0.003 | Claude Sonnet 多次调用：估计 $0.05-0.20+（取决于研究阶段 token 量）|
| **运行环境** | 任意 Python 环境 + API key | 强依赖 Claude Code（WebSearch/Task/Bash 工具）|

---

## 七、复刻成本评估

用 Python + DeepSeek + Firecrawl 复刻 blog-write 方法论的可行性分析：

### 可以复刻的部分

| 方法 | 复刻难度 | 说明 |
|------|---------|------|
| Answer-first 格式规范 | ⭐ 低 | 加到 system prompt，已经有类似逻辑 |
| 12 种内容模板结构 | ⭐ 低 | 把模板骨架注入 prompt 即可 |
| TL;DR / Key Takeaways 格式 | ⭐ 低 | prompt 约束 |
| Citation Capsule（40-60 词可引用段）| ⭐ 低 | prompt 规范 |
| 信息增益标记（ORIGINAL DATA 等）| ⭐ 低 | prompt 规范 |
| FAQ schema 结构 | ⭐ 低 | 已有实现 |
| 禁用 AI 套话列表 | ⭐ 低 | prompt 黑名单 |
| BRAND.md / VOICE.md 持久化 | ⭐⭐ 中 | 自己写两个 markdown 文件，注入到 04_generate 的 system prompt |
| blog-factcheck 的 URL + 数值核实 | ⭐⭐ 中 | 用 requests 抓源页 + 正则/字符串搜索；可以复刻但不如 WebFetch 稳健 |
| 100 分制评分 rubric | ⭐⭐ 中 | 另一次 LLM call 做审稿，评分标准可参考 quality-scoring.md |

### 无法复刻（或代价极高）的部分

| 能力 | 原因 |
|------|------|
| 实时 SERP 分析 | 需要 WebSearch 或第三方 SERP API（DataForSEO 有 SERP 接口，但额外成本）|
| 联网图片搜索 + 下载 | 需要 Pixabay/Unsplash API，图片版权处理复杂 |
| SVG 图表自动生成（blog-chart）| 需要让 LLM 生成正确的 SVG XML，debug 成本高 |
| patchright 视觉验证（Gate 3）| 需要安装 Chromium，适合 CI 而非轻量脚本 |
| 多 agent 自动迭代循环 | 需要 orchestration 框架；用 subprocess 可以模拟但逻辑复杂 |
| NotebookLM 一手数据访问 | 没有公开 API |
| 音频叙述（Gemini TTS）| 需要 Gemini API，另外收费 |

**结论**：核心方法论（格式规范 + 约束 + 单步 factcheck）可以用 70% 的代价复刻。多 agent 自动迭代、实时 SERP、视觉验证这三块不值得复刻——复刻出来会比 blog-write 更脆而不是更强。

---

## 八、最终建议

### 值不值得集成？

**结论：不建议全量集成，建议部分借鉴方法论。**

理由如下：

**你的项目的核心约束**：
1. 运行环境是 Python 脚本（`run_pipeline.py`），不是 Claude Code 交互会话
2. 生成模型是 DeepSeek，不是 Claude（blog-write skill 直接绑定 Claude Code 环境）
3. 最大价值在于**批量自动化**（多分类、无人值守）；blog-write 的 5-20 分钟/篇 + 人工审 outline 步骤与此相悖
4. product_specs.json 的参数约束是你项目的唯一核心护城河，blog-write 没有对应机制

**blog-write 真正值钱的是什么**：
- FLOW 证据三元组（年份锚 + 发布方名 + URL）
- Citation Capsule 模式（40-60 词自成体系的可引用段落）
- 100 分制评分 rubric（可借来当 prompt 的审稿标准）
- 12 种内容模板的骨架结构

### 最划算的集成方式：**借鉴 Prompt，不引入依赖**

具体行动（3 步，改动量小）：

**1. 在 04_generate.py 的 system prompt 里加入 FLOW 三元组规范**

```
每次引用外部数据时，必须同时满足：
① 正文中出现年份（"In 2025," 或 "As of 2025,"，不能只在括号里）
② 内联引用写明发布方 + 文件名（如 "Rheonics, Process Viscometer Guide, 2025"）
③ 文末 Sources 段落包含 URL + retrieved 日期
如果无法满足上述条件，改为定性描述，不引用具体数字。
```

**2. 加入 Citation Capsule 要求**

```
每个主要 H2 section 内，必须包含一段 40-60 词的"可引用段落"：
- 自成体系（无需上下文即可理解）
- 包含一个具体数据点 + 来源归属
- 用陈述句式，非问句
```

**3. 参考 12 种模板骨架为不同分类指定结构**

对 Oil and Gas 类博客用 `comparison` 或 `how-to-guide` 骨架，让 DeepSeek 生成结构更统一的文章，减少随机性。

---

### 不集成的最佳替代方案

维持现有架构，用以下方式弥补差距：

| 差距 | 补偿方案 |
|------|---------|
| 无实时数据 | DataForSEO 提供的竞品内容已在 enriched 关键词里；维持现状 |
| 无图片 | 博客已有 `[TODO: add cover image URL]` 占位符，人工审阶段填 |
| 无视觉验证 | 现有 `pipeline_report.md` + 人工审 drafts/ 已覆盖主要风险 |
| URL factcheck 不够深 | 现在的 HTTP 200 检测已经足够防范 UUID 幻觉链接，这是最大风险 |
| 缺少 AI 套话过滤 | 可选：在 factcheck 步骤加 banned phrase 扫描（10 行代码） |

---

*调研完毕。结论一句话：blog-write 是为 Claude Code 交互写作设计的，你的场景是 Python 批量自动化 + DeepSeek + 严格参数约束，两者目标不同。最有价值的是借鉴它的方法论（FLOW 三元组 + Citation Capsule + 评分 rubric），而不是引入它的依赖链。*
