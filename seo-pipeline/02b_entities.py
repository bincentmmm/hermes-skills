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
