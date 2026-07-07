import json, os, re, sys
from openai import OpenAI
import config
import feature_dict
from utils import log_error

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
