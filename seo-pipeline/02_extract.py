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
    system_msg = (
        "You are an SEO analyst for the viscometer industry. "
        "The user will provide article content. Analyze it and return a JSON object with:\n"
        '- "summary": 3-sentence summary\n'
        '- "keywords": list of 10 SEO keywords, each as {"keyword": "...", "intent": "informational|commercial|transactional"}\n'
        "Return only valid JSON, no other text."
    )
    user_msg = (
        f"<article_title>{article['title']}</article_title>\n\n"
        f"<article_content>{article['content'][:3000]}</article_content>"
    )
    response = client.chat.completions.create(
        model=config.DEEPSEEK_MODEL,
        messages=[
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_msg},
        ],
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

    if not config.DEEPSEEK_API_KEY or config.DEEPSEEK_API_KEY == "sk-...":
        print("ERROR: Set DEEPSEEK_API_KEY environment variable.")
        sys.exit(1)

    client = OpenAI(api_key=config.DEEPSEEK_API_KEY, base_url=config.DEEPSEEK_BASE_URL)
    results = []
    skipped = 0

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
                    skipped += 1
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
    print(f"\nExtracted {len(all_kws)} keywords from {len(results)} articles ({skipped} skipped)")
    print("Sample:", ", ".join(all_kws[:15]))
    print(f"Excel: {xlsx_path}")

    if input("Continue to categorization? [y/n]: ").strip().lower() != "y":
        sys.exit(0)

if __name__ == "__main__":
    main()
