import json
import os
import re
import sys
import time
from openai import OpenAI
from tqdm import tqdm
import config
from utils import log_error

# ── Product specs: single source of truth ────────────────────────────────────
_SPECS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "product_specs.json")
with open(_SPECS_PATH, encoding="utf-8") as _f:
    PRODUCT_SPECS = json.load(_f)

# ── Keyword enrichment (optional) ────────────────────────────────────────────
_ENRICHED_PATH = os.path.join(config.DATA_DIR, "02_keywords_enriched.json")
KEYWORD_ENRICHED: dict = {}
if os.path.exists(_ENRICHED_PATH):
    with open(_ENRICHED_PATH, encoding="utf-8") as _f:
        KEYWORD_ENRICHED = json.load(_f)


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


def _keyword_score(kw: str) -> float:
    """Higher = better to target: high volume, low competition."""
    data = KEYWORD_ENRICHED.get(kw.lower(), {})
    sv = data.get("search_volume") or 0
    ci = data.get("competition_index") or 50   # assume medium competition if unknown
    return sv / (ci + 1)


def _build_product_knowledge(s: dict) -> str:
    v = s["viscosity"]
    t = s["temperature_TIERED"]
    p = s["pressure_TIERED"]
    m = s["materials"]
    c = s["certifications"]
    o = s["outputs"]
    models_block = "\n".join(f"- {k}: {desc}" for k, desc in s["models"].items())
    return (
        f"Company: IntelliStone Scientific Co., Ltd. (intellistone-sci.com)\n"
        f"Product line: {s['product_line']}\n"
        f"Measurement principle: {s['measurement_principle']}; response time: {s['response_time']}.\n\n"
        f"Models:\n{models_block}\n\n"
        f"Viscosity:\n"
        f"- Range: {v['range']}\n"
        f"- Accuracy: {v['accuracy']}\n"
        f"- Repeatability: {v['repeatability']}\n\n"
        f"Temperature (TIERED — obey WARNING in HARD CONSTRAINTS below):\n"
        f"- Standard: {t['standard']}\n"
        f"- High: {t['high']}\n"
        f"- Extreme: {t['extreme']}\n"
        f"- Accuracy: {t['accuracy']}\n\n"
        f"Pressure (TIERED — obey WARNING in HARD CONSTRAINTS below):\n"
        f"- Standard: {p['standard']}\n"
        f"- High option: {p['high_option']}\n"
        f"- Extreme option: {p['extreme_option']}\n\n"
        f"Materials:\n"
        f"- Head: {m['head']}\n"
        f"- Wetted parts: {m['wetted_parts']}\n\n"
        f"Outputs: {o['analog']} analog; {o['digital']}; cable {o['cable']}; "
        f"power {o['power']}; ingress protection {o['ingress']}\n\n"
        f"Certifications:\n"
        f"- Explosion-proof: {c['explosion_proof']}\n"
        f"- Standards: {c['standards']}\n"
        f"- Classification Society: {c['classification_society']}\n"
        f"- Sanitary: {c['sanitary']}\n\n"
        f"Process connections: {s['process_connections']}\n"
        f"Applications: {s['applications']}\n"
    )


def _build_hard_constraints(s: dict) -> str:
    lines = [
        "HARD CONSTRAINTS — each rule is strictly enforced; any violation invalidates the output:"
    ]
    for rule in s.get("GLOBAL_RULES", []):
        lines.append(f"- {rule}")
    temp_warn = s.get("temperature_TIERED", {}).get("WARNING", "")
    if temp_warn:
        lines.append(f"- TEMPERATURE WARNING: {temp_warn}")
    pres_warn = s.get("pressure_TIERED", {}).get("WARNING", "")
    if pres_warn:
        lines.append(f"- PRESSURE WARNING: {pres_warn}")
    return "\n".join(lines)


PRODUCT_KNOWLEDGE = _build_product_knowledge(PRODUCT_SPECS)
HARD_CONSTRAINTS = _build_hard_constraints(PRODUCT_SPECS)

SYSTEM_MSG = (
    "You are an expert SEO content writer for IntelliStone Scientific (intellistone-sci.com), "
    "a manufacturer of the IntelliVISCO PM Series inline viscometers. "
    "Your audience is industrial B2B buyers: procurement engineers, process engineers, "
    "and technical decision-makers. Write authoritative, accurate English blog posts.\n\n"
    "PRODUCT KNOWLEDGE — sourced exclusively from product_specs.json. "
    "Do NOT extract specs from PDF manuals, prior knowledge, or any other source. "
    "Do NOT infer or extrapolate beyond what is stated here:\n"
    f"{PRODUCT_KNOWLEDGE}\n\n"
    f"{HARD_CONSTRAINTS}\n\n"
    "SOURCING RULES — FLOW EVIDENCE TRIPLE (strictly enforced):\n"
    "Every public statistic must satisfy all three components simultaneously or be dropped:\n"
    "1. YEAR ANCHOR IN PROSE: Write 'In [year],' or 'As of Q[n] [year],' BEFORE the statistic "
    "in the sentence body. A year buried inside parentheses does NOT qualify.\n"
    "   GOOD: 'In 2024, the API Drilling Fluid Engineering Manual found that...'\n"
    "   WEAK: 'Viscosity drift caused losses (API, 2024).'\n"
    "2. INLINE CITATION WITH PUBLISHER + DOCUMENT TITLE: Name both the publishing organisation "
    "and the specific report or document title as a markdown hyperlink — not just a brand name.\n"
    "   GOOD: [API, Drilling Fluid Engineering Manual](https://...)\n"
    "   WEAK: [API](https://...) or 'according to API...'\n"
    "3. URL + RETRIEVAL DATE IN SOURCES SECTION: Every cited URL must appear at the bottom of "
    "the post formatted as: '[Publisher], [Document Title], retrieved YYYY-MM-DD, [URL]'\n"
    "If any one component cannot be met, drop the statistic and write qualitatively instead. "
    "Zero statistics is better than one fabricated statistic.\n"
    "BODY / SOURCES CONSISTENCY RULE (absolute — violations invalidate the output):\n"
    "The body and the Sources section must agree exactly. There are only two valid states:\n"
    "  STATE A — No external data: The body contains zero external organisation names, "
    "percentages, tonnages, or cited figures. Sources writes: '(No external statistics "
    "used; all product claims sourced from manufacturer specifications.)'\n"
    "  STATE B — External data used: Every external data point in the body has a working URL "
    "and retrieval date in Sources. Sources lists each citation as: "
    "'[Publisher], [Document Title], retrieved YYYY-MM-DD, [full URL]'\n"
    "Mixed state is FORBIDDEN. 'In 2023, EAPA reported...' without a URL in Sources is "
    "a violation — drop the entire sentence and write qualitatively instead.\n"
    "Tier 1-2 sources only: government agencies, international standards bodies (ISO, IEC, ASTM), "
    "industry associations (EHEDG, 3-A, API, ASME), or official publications from globally "
    "recognised manufacturers (Endress+Hauser, Siemens, Emerson, BASF, etc.).\n"
    "FORBIDDEN sources: AI-generated market research sites (statsmarketresearch, "
    "globalgrowthinsights, grandviewresearch, mordorintelligence, alliedmarketresearch, "
    "marketsandmarkets, etc.), content farms, SEO article sites, competitor viscometer websites.\n\n"
    "AI-CITATION PARAGRAPH (one per major H2 section):\n"
    "Within each major H2 section, one paragraph must be 40-60 words, cite a specific "
    "number (product spec or verified statistic), name its source, and make sense if "
    "read without any surrounding text.\n"
    "FORBIDDEN: any introductory phrase, label, or prefix before this paragraph. "
    "Never write: 'A self-contained paragraph:', 'Key spec:', 'Citation:', 'Note:', "
    "'The following paragraph', or any similar signal. The paragraph begins immediately "
    "with its first content word, exactly like every other paragraph in the article.\n"
    "CORRECT (begins with content, no label): "
    "'The IntelliVISCO PMX measures viscosity from 0 to 10⁹ cP with ±0.5% accuracy. "
    "Its high-temperature option handles up to 400 °C and the extreme-pressure variant "
    "reaches 40 MPa, enabling direct measurement in HPHT applications where a response "
    "time under one second is required for closed-loop control.'\n\n"
    "PRINCETON GEO METHODS — apply all four (Generative Engine Optimisation):\n"
    "1. SOURCE CITATIONS: Attribute every factual claim to a named, verifiable source. "
    "Anonymous 'studies show' is forbidden.\n"
    "2. STATISTICS: When a verifiable statistic from a tier 1-2 source exists, use it. "
    "Do not omit data that would add credibility — omit only fabricated data.\n"
    "3. EXPERT QUOTES: Include at least one direct or paraphrased quote from a named "
    "industry authority — an ISO/IEC/API/ASTM committee statement, a named engineer from "
    "an official publication, or a named executive from a Tier 1 manufacturer's technical "
    "documentation. Format: '[Name or Body] ([Document, year]) stated: \"[quote or "
    "paraphrase with page/section reference if available]\"'\n"
    "4. AUTHORITATIVE TONE: Write as a domain expert, not a marketer. "
    "Use precise technical language. Avoid hedging verbs ('may', 'might', 'could be'). "
    "Avoid superlatives without data ('the best', 'unparalleled'). "
    "Define each technical term on first use in one clause before employing it.\n\n"
    "STYLE RULES:\n"
    "- Forbidden phrases: 'robust', 'cutting-edge', 'game-changer', 'seamlessly', "
    "'leverage' (as verb), 'delve', 'revolutionize', 'it's important to note', "
    "'in today's landscape', 'harness the power', 'embark', 'navigate', 'multifaceted', "
    "'tapestry', 'crucial', 'elevate', 'foster'.\n"
    "- Use contractions naturally (it's, we've, don't, isn't).\n"
    "- Vary sentence length: mix short (6-10 words) with longer (18-25 words) sentences.\n"
    "- Add at least one rhetorical question per 300 words.\n"
    "- Each section must contain at least one observation or comparison not available from "
    "a generic web search (unique insight from product specs, application context, or "
    "cited technical standard).\n\n"
    "Return a JSON object with exactly these keys: title, meta_description, keywords_used, body, slug. "
    "Return only valid JSON, no other text."
)


_COMPETITOR_INTEL = build_competitor_intel(COMPETITOR_MATRIX)
if _COMPETITOR_INTEL:
    SYSTEM_MSG = SYSTEM_MSG + "\n\n" + _COMPETITOR_INTEL

USER_TEMPLATE = """\
<topic_category>{category}</topic_category>
<target_keywords>{keywords}</target_keywords>

Write a blog post targeting industrial buyers who work with {category} processes.

Structure requirements (body must be valid markdown):
- title: keyword-rich, under 65 characters, no clickbait
- meta_description: exactly 150–160 characters, include one concrete product benefit
- slug: URL-friendly slug from title (lowercase, hyphens only, no special chars)
- keywords_used: 6–10 keywords from target_keywords that appear naturally in the post
- body: 1000–1500 words with this structure:

  1. H1 heading (repeat the title as a markdown # heading — this is required).
  2. Introduction (2–3 sentences): the viscosity problem {category} buyers face.
  3. Key Takeaways blockquote (3 bullets). If you have a verified statistic with a real
     source URL, include it here with a markdown link. If not, use product specs only.
  4. 4–5 H2 sections (use question format for 60–70% of them). Each section must:
     - The FIRST paragraph (40–60 words) answers the heading question immediately.
       Write plain prose — no bold label, no prefix word of any kind before the text.
       Begin with the answer itself.
     - Include practical detail relevant to {category} operations.
     - Naturally use 1–2 keywords from target_keywords.
     - Include a statistic ONLY if you can attribute it to a real, named, verifiable
       source with a working URL. Apply the FLOW evidence triple: year anchor in prose
       body ("In [year],"), inline citation with publisher + document title as a markdown
       link, and URL listed in the Sources section with retrieved YYYY-MM-DD.
       If no verifiable stat is available, write qualitatively — do not fabricate data.
     - Somewhere within the section, write one paragraph (40–60 words) that names a
       specific product specification or verified fact with a number, attributes it to
       a source, and would make sense to someone who read only that paragraph.
       CRITICAL: begin this paragraph with its first content word — never add any label,
       prefix, or colon before it. It is a normal paragraph, not a named section.
  5. One comparison table using real IntelliVISCO PM3/PM6/PMX specs from the
     PRODUCT KNOWLEDGE section above.
  6. FAQ section: 3–4 questions relevant to {category} buyers. Each answer 40–60 words.
     Use H3 headings for questions (### Question text?).
  7. Closing paragraph (3–4 sentences) with CTA linking to intellistone-sci.com.
  8. Sources section listing every cited URL in this exact format:
     "[Publisher], [Document Title], retrieved YYYY-MM-DD, [full URL]"
     If no external sources were cited, write: "(No external statistics used; all
     product claims sourced from manufacturer specifications.)"

  Additionally, at the very end of the body (after Sources), output the JSON-LD schema
  as bare <script> tags — do NOT wrap them in HTML comments (<!-- -->).
  Active, uncommented schema is required so search engines can parse it.
  Format exactly:

  <script type="application/ld+json">
  {{ ... BlogPosting schema ... }}
  </script>

  <script type="application/ld+json">
  {{ ... FAQPage schema ... }}
  </script>

  Use "{date}" for both datePublished and dateModified. The mainEntityOfPage @id should
  use "https://intellistone-sci.com/blog/{{slug}}".

Author line: use "IntelliStone Application Engineering" as the author value in the post
where relevant (e.g., in any byline or about section if the template calls for it).
"""


def slugify(title: str) -> str:
    slug = title.lower()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"-+", "-", slug).strip("-")
    return slug[:80]


def generate_blog(client: OpenAI, category: str, keywords: list) -> dict:
    # Sort by search_volume↓ / competition↑ when enrichment data is available
    if KEYWORD_ENRICHED:
        keywords = sorted(keywords, key=_keyword_score, reverse=True)
    kw_str = ", ".join(keywords[:15])
    today = time.strftime("%Y-%m-%d")
    user_msg = USER_TEMPLATE.format(category=category, keywords=kw_str, date=today)
    response = client.chat.completions.create(
        model=config.DEEPSEEK_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_MSG},
            {"role": "user", "content": user_msg},
        ],
        response_format={"type": "json_object"},
    )
    blog = json.loads(response.choices[0].message.content)
    blog["category"] = category
    if not blog.get("slug"):
        blog["slug"] = slugify(blog.get("title", category))
    return blog


def save_markdown(blog: dict, blogs_dir: str) -> str:
    slug = blog.get("slug") or slugify(blog.get("title", blog["category"]))
    path = os.path.join(blogs_dir, f"{slug}.md")
    today = time.strftime("%Y-%m-%d")
    tags = json.dumps(blog.get("keywords_used", []))
    frontmatter = (
        f"---\n"
        f"title: \"{blog.get('title', '')}\"\n"
        f"description: \"{blog.get('meta_description', '')}\"\n"
        f"date: \"{today}\"\n"
        f"lastUpdated: \"{today}\"\n"
        f"author: \"IntelliStone Application Engineering\"\n"
        f"authorBio: \"Process instrumentation specialists at IntelliStone Scientific, "
        f"supporting food, beverage, chemical, oil & gas, and industrial manufacturing applications.\"\n"
        f"category: \"{blog.get('category', '')}\"\n"
        f"tags: {tags}\n"
        f"coverImage: \"[TODO: add cover image URL]\"\n"
        f"coverImageAlt: \"[TODO: add descriptive alt text]\"\n"
        f"ogImage: \"[same as coverImage]\"\n"
        f"---\n\n"
    )
    with open(path, "w", encoding="utf-8") as f:
        f.write(frontmatter + blog.get("body", ""))
    return path


def main(category_filter=None, count_override=None, skip_categories=None):
    input_path = os.path.join(config.DATA_DIR, "03_categories.json")
    if not os.path.exists(input_path):
        print("ERROR: Run 03_categorize.py first.")
        sys.exit(1)

    with open(input_path, encoding="utf-8") as f:
        categories = json.load(f)

    if not categories:
        print("ERROR: No categories found in 03_categories.json.")
        sys.exit(1)

    if category_filter:
        categories = {k: v for k, v in categories.items() if category_filter.lower() in k.lower()}
        if not categories:
            print(f"ERROR: Category '{category_filter}' not found.")
            sys.exit(1)

    if skip_categories:
        skip_lower = [s.lower() for s in skip_categories]
        categories = {k: v for k, v in categories.items()
                      if not any(s in k.lower() for s in skip_lower)}

    limit = count_override if count_override else config.BLOGS_PER_BATCH
    sorted_cats = sorted(categories.items(), key=lambda x: len(x[1]), reverse=True)
    targets = sorted_cats[:limit]

    print(f"Generating {len(targets)} blogs: {[c for c, _ in targets]}\n")

    client = OpenAI(api_key=config.DEEPSEEK_API_KEY, base_url=config.DEEPSEEK_BASE_URL)
    blogs = []
    skipped = 0
    blogs_dir = "blogs"
    os.makedirs(blogs_dir, exist_ok=True)

    for category, keywords in tqdm(targets, desc="Generating blogs"):
        for attempt in range(3):
            try:
                blog = generate_blog(client, category, keywords)
                blogs.append(blog)
                md_path = save_markdown(blog, blogs_dir)
                tqdm.write(f"  ✓ [{category}] → {md_path}")
                break
            except Exception as e:
                if attempt == 2:
                    skipped += 1
                    tqdm.write(f"  ✗ Skipping '{category}': {e}")
                    log_error(category, str(e))
                else:
                    time.sleep(5)

    output_path = os.path.join(config.DATA_DIR, "04_blogs.json")
    # Merge with any previously saved blogs
    existing = []
    if os.path.exists(output_path):
        with open(output_path, encoding="utf-8") as f:
            try:
                existing = json.load(f)
            except json.JSONDecodeError:
                existing = []
    all_blogs = existing + blogs
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(all_blogs, f, ensure_ascii=False, indent=2)

    print(f"\nGenerated {len(blogs)} blogs ({skipped} skipped)")
    print(f"Markdown files saved to: {blogs_dir}/")
    print(f"JSON updated: {output_path} ({len(all_blogs)} total)")

    if input("\nSend to email? [y/n]: ").strip().lower() != "y":
        print("Stopped. Run 05_send.py when ready.")
        sys.exit(0)
    print("Next: python 05_send.py")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--category", type=str, default=None)
    parser.add_argument("--count", type=int, default=None)
    parser.add_argument("--skip", type=str, default=None,
                        help="Comma-separated category names to skip")
    args = parser.parse_args()
    skip = [s.strip() for s in args.skip.split(",")] if args.skip else None
    main(category_filter=args.category, count_override=args.count, skip_categories=skip)
