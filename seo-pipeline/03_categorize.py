import json
import os
import sys
import time
from openai import OpenAI
import config
from utils import log_error

def categorize_keywords(client: OpenAI, keywords: list) -> dict:
    kw_text = "\n".join(f"- {kw}" for kw in keywords)
    system_msg = (
        "You are an SEO expert for industrial viscometer products. "
        "Group the provided keywords into 5–10 meaningful SEO topic categories. "
        "Return a JSON object where keys are category names and values are lists of keywords. "
        "Return only valid JSON, no other text."
    )
    user_msg = f"<keywords>\n{kw_text}\n</keywords>"
    response = client.chat.completions.create(
        model=config.DEEPSEEK_MODEL,
        messages=[
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_msg},
        ],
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
    if not all_keywords:
        print("ERROR: No keywords found. Check 02_keywords.json.")
        sys.exit(1)

    print(f"Categorizing {len(all_keywords)} unique keywords ...")

    client = OpenAI(api_key=config.DEEPSEEK_API_KEY, base_url=config.DEEPSEEK_BASE_URL)

    for attempt in range(3):
        try:
            categories = categorize_keywords(client, all_keywords)
            break
        except Exception as e:
            if attempt == 2:
                print(f"ERROR: Failed to categorize keywords after 3 attempts: {e}")
                log_error("categorize_keywords", str(e))
                sys.exit(1)
            else:
                print(f"Retry {attempt + 1}/3 ...")
                time.sleep(5)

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
    print("Next: python 04_generate.py")

if __name__ == "__main__":
    main()
