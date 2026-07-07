import json
import os
import sys
import time
from firecrawl import V1FirecrawlApp, V1ScrapeOptions
from tqdm import tqdm
import config
from utils import log_error
from urllib.parse import urlparse

def is_viscometer_related(title: str, url: str) -> bool:
    text = (title + " " + url).lower()
    return any(kw.lower() in text for kw in config.VISCOMETER_KEYWORDS)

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

def crawl_site(app: V1FirecrawlApp, site_url: str, map_limit: int = 150, max_articles: int = 100) -> list:
    # Step 1: discover URLs via map_url with retry (SSL resets on slow/large requests)
    map_result = None
    for attempt in range(3):
        try:
            map_result = app.map_url(site_url, limit=map_limit)
            break
        except Exception as e:
            if attempt == 2:
                raise
            print(f"  map_url attempt {attempt + 1} failed ({e}), retrying in 5s ...")
            time.sleep(5)
    all_links = map_result.links or []

    # Step 2: filter for viscometer-related URLs
    visc_links = [l for l in all_links if is_viscometer_related("", l)]
    visc_links = visc_links[:max_articles]
    print(f"  {len(all_links)} URLs discovered → {len(visc_links)} viscometer-related (scraping up to {max_articles})")

    # Step 3: scrape each URL individually
    articles = []
    for url in tqdm(visc_links, desc=f"  Scraping {site_url}", leave=False):
        try:
            page = app.scrape_url(url, formats=["markdown"])
            metadata = page.metadata or {}
            title = metadata.get("title") or page.title or ""
            content = page.markdown or ""
            if len(content) > 500:
                articles.append({
                    "url": url, "site": site_url, "title": title, "content": content,
                    "brand": brand_for_url(url),
                    "page_type": classify_page_type(url),
                })
        except Exception as e:
            log_error(url, str(e))

    return articles

def main(test_mode: bool = False, site_override: str = None):
    api_key = config.FIRECRAWL_API_KEY or os.getenv("FIRECRAWL_API_KEY", "")
    if not api_key:
        print("ERROR: Set FIRECRAWL_API_KEY environment variable.")
        sys.exit(1)

    app = V1FirecrawlApp(api_key=api_key)
    os.makedirs(config.DATA_DIR, exist_ok=True)
    all_articles = []

    if site_override:
        sites = [site_override]
    elif test_mode:
        sites = config.COMPETITOR_URLS[:1]
    else:
        sites = config.COMPETITOR_URLS
    map_limit = 50 if test_mode else 150
    max_articles = 3 if test_mode else 100

    if test_mode:
        print(f"[TEST MODE] 1 site, discover up to {map_limit} URLs, scrape up to {max_articles} articles")

    for site_url in sites:
        print(f"Crawling {site_url} ...")
        try:
            articles = crawl_site(app, site_url, map_limit=map_limit, max_articles=max_articles)
            print(f"  Scraped {len(articles)} articles")
            all_articles.extend(articles)
        except Exception as e:
            print(f"  ERROR: {e}")
            log_error(site_url, str(e))

    output_path = os.path.join(config.DATA_DIR, "01_articles.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(all_articles, f, ensure_ascii=False, indent=2)

    print(f"\nTotal articles saved: {len(all_articles)} → {output_path}")
    if test_mode:
        print("Test run complete. Check data/01_articles.json, then run: python 01_crawl.py for full crawl.")
        return
    if input("Continue to keyword extraction? [y/n]: ").strip().lower() != "y":
        sys.exit(0)
    print("Next: python 02_extract.py")

if __name__ == "__main__":
    test_mode = "--test" in sys.argv
    site_override = next((a for a in sys.argv[1:] if a.startswith("http")), None)
    main(test_mode=test_mode, site_override=site_override)
