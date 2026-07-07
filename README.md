# Hermes Blog Skills

Vincent 的 30 个博客写作 SEO 全套技能，适用于 [Hermes Agent](https://github.com/NousResearch/hermes-agent)。

## 安装

```bash
git clone https://github.com/Treasurewizz/hermes-blog-skills.git
cp -r hermes-blog-skills/blog* ~/.hermes/skills/
# 在 Hermes 中输入 /reload-skills
```

或直接下载 zip：

```bash
curl -L https://github.com/Treasurewizz/hermes-blog-skills/archive/refs/heads/main.zip -o blog.zip
unzip blog.zip && cp -r hermes-blog-skills-main/blog* ~/.hermes/skills/
```

## 包含技能（30个）

| 类别 | 技能 |
|------|------|
| 核心写作 | blog-write, blog-outline, blog-brief, blog-rewrite, blog-repurpose |
| SEO | blog-seo-check, blog-schema, blog-cannibalization, blog-geo, blog-taxonomy |
| 多语言 | blog-translate, blog-localize, blog-multilingual, blog-locale-audit |
| 内容策略 | blog-strategy, blog-cluster, blog-calendar, blog-persona, blog-brand |
| 研究 | blog-discourse, blog-factcheck, blog-google, blog-notebooklm, blog-competitor-intelligence |
| 质量 | blog-audit, blog-analyze, blog-flow |
| 素材 | blog-image, blog-chart, blog-audio |

详细说明见 [SKILLS.md](SKILLS.md)

## 示例

`seo-pipeline/` 目录包含 SEO 优化的博客产出示例。
