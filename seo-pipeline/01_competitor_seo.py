#!/usr/bin/env python3
"""
Stage 1 — 竞品 SEO 域名实力分析
调用 DataForSEO Labs ranked_keywords API，获取每个竞品域名的：
  - 有机关键词总数、ETV（流量价值）
  - 排名分布（#1, #2-3, #4-10, 首页Top10）
  - 粘度相关关键词 Top 排名（含具体URL）
输出: data/competitor_seo.json
"""

import json
import os
import sys
import time
import base64
from collections import defaultdict
from urllib.parse import urlparse

import requests

# ── Config ─────────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

sys.path.insert(0, BASE_DIR)
try:
    import config as cfg
    DFS_LOGIN = cfg.DATAFORSEO_LOGIN
    DFS_PASSWORD = cfg.DATAFORSEO_PASSWORD
except ImportError:
    DFS_LOGIN = os.getenv("DATAFORSEO_LOGIN", "")
    DFS_PASSWORD = os.getenv("DATAFORSEO_PASSWORD", "")

BRAND_MAP = {
    "rheonics.com": "Rheonics",
    "hydramotion.com": "Hydramotion",
    "nelsontech.com": "Hydramotion",
    "anton-paar.com": "Anton Paar",
    "sofraser.com": "Sofraser",
    "marimex.de": "Marimex",
    "marimex-america.com": "Marimex",
    "brookfieldengineering.com": "Brookfield",
    "unchainedlabs.com": "Unchained Labs",
    "promix-solutions.com": "Promix",
    "westech-ind.com": "Westech",
    "cambridgeviscosity.com": "Cambridge Viscosity",
    "intellistone-sci.com": "IntelliStone",
}

COMPETITOR_DOMAINS = [
    "rheonics.com", "sofraser.com", "brookfieldengineering.com",
    "hydramotion.com", "cambridgeviscosity.com", "anton-paar.com",
    "unchainedlabs.com", "promix-solutions.com", "marimex.de",
    "westech-ind.com", "intellistone-sci.com", "sys.nelsontech.com",
]

VISCO_FILTER_TERMS = [
    "visco", "rheo", "viscous", "shear", "newtonian",
    "density meter", "vibrating",
]

# ── API helpers ────────────────────────────────────────────────────────────────

def _auth_header():
    creds = f"{DFS_LOGIN}:{DFS_PASSWORD}"
    return {"Authorization": f"Basic {base64.b64encode(creds.encode()).decode()}",
            "Content-Type": "application/json"}

def _call_api(endpoint: str, payload: list, retries: int = 3) -> dict:
    """Call DataForSEO API with retry. Returns parsed JSON or raises."""
    headers = _auth_header()
    last_error = None
    for attempt in range(retries):
        try:
            r = requests.post(
                f"https://api.dataforseo.com{endpoint}",
                headers=headers, json=payload, timeout=60
            )
            data = r.json()
            # Check for 402 (payment required) early
            for task in data.get("tasks", []):
                if task.get("status_code") == 40200:
                    raise RuntimeError(
                        f"DataForSEO 402: insufficient funds. "
                        f"Message: {task.get('status_message', '')}"
                    )
            return data
        except RuntimeError:
            raise  # don't retry 402 errors
        except Exception as e:
            last_error = e
            if attempt < retries - 1:
                wait = (attempt + 1) * 5
                print(f"    Retry {attempt + 1}/{retries} in {wait}s...")
                time.sleep(wait)
    raise last_error


def get_domain_metrics(domain: str, limit: int = 50) -> dict:
    """
    Get ranked keywords + organic metrics for a domain.
    Returns {metrics: {...}, keywords: [...]}
    """
    payload = [{
        "language_code": "en",
        "location_code": 2840,  # United States
        "target": domain,
        "limit": limit,
        "order_by": ["keyword_data.keyword_info.search_volume,desc"],
    }]

    data = _call_api("/v3/dataforseo_labs/google/ranked_keywords/live", payload)

    result = {"metrics": None, "keywords": [], "visco_keywords": []}

    for task in data.get("tasks", []):
        for item in (task.get("result") or []):
            # Extract domain-level metrics
            result["metrics"] = item.get("metrics", {}).get("organic", {})

            # Extract individual keyword items
            for kw_item in item.get("items", []):
                kd = kw_item.get("keyword_data", {})
                ki = kd.get("keyword_info", {})
                rse = kw_item.get("ranked_serp_element", {})
                serp = rse.get("serp_item", {})

                entry = {
                    "keyword": kd.get("keyword", ""),
                    "search_volume": ki.get("search_volume") or 0,
                    "cpc": ki.get("cpc") or 0,
                    "competition": ki.get("competition") or 0,
                    "rank_absolute": serp.get("rank_absolute"),
                    "url": serp.get("url", ""),
                }
                result["keywords"].append(entry)

                # Check if viscosity-related
                kw_lower = entry["keyword"].lower()
                if any(term in kw_lower for term in VISCO_FILTER_TERMS):
                    result["visco_keywords"].append(entry)

    return result


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    output_path = os.path.join(DATA_DIR, "competitor_seo.json")

    # Load cache if exists
    cached = {}
    if os.path.exists(output_path):
        with open(output_path, encoding="utf-8") as f:
            cached = json.load(f)
        print(f"Loaded cache: {len(cached)} domains")

    results = {}
    cost_estimate = 0.0

    for domain in COMPETITOR_DOMAINS:
        brand = BRAND_MAP.get(domain, domain)

        # Skip if already in cache (unless --force)
        if domain in cached and "--force" not in sys.argv:
            print(f"  ↷ {brand} ({domain}): cached")
            results[domain] = cached[domain]
            continue

        print(f"  ▶ {brand} ({domain}): querying DataForSEO...")
        try:
            data = get_domain_metrics(domain)
            m = data["metrics"]
            vk = data["visco_keywords"]

            metrics_str = f"{m.get('count',0)} kw, ETV={m.get('etv',0):,.0f}"
            visco_str = f"{len(vk)} visco-related" if vk else "no visco keywords"
            print(f"    ✓ {metrics_str}, {visco_str}")

            # Show top 3 visco keywords
            top3 = sorted(vk, key=lambda x: -x["search_volume"])[:3]
            for t in top3:
                print(f"      #{t['rank_absolute']} {t['keyword'][:50]} (SV={t['search_volume']:,}) → {t['url'][:80]}")

            results[domain] = {
                "domain": domain,
                "brand": brand,
                "metrics": {
                    "total_keywords": m.get("count", 0),
                    "etv": m.get("etv", 0),
                    "pos_1": m.get("pos_1", 0),
                    "pos_2_3": m.get("pos_2_3", 0),
                    "pos_4_10": m.get("pos_4_10", 0),
                    "is_new": m.get("is_new", 0),
                    "is_up": m.get("is_up", 0),
                    "is_down": m.get("is_down", 0),
                },
                "top_keywords": data["keywords"][:30],
                "visco_keywords": data["visco_keywords"],
            }

        except RuntimeError as e:
            print(f"    ✗ {e}")
            # Save partial results and exit
            results[domain] = {
                "domain": domain,
                "brand": brand,
                "error": str(e),
            }

        # Pause between domains
        time.sleep(0.5)

    # Save
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    # Summary
    successful = sum(1 for v in results.values() if "error" not in v)
    print(f"\n{'='*50}")
    print(f"  Complete: {successful}/{len(COMPETITOR_DOMAINS)} domains")
    print(f"  Saved: {output_path}")
    print()
    for domain, data in sorted(results.items(),
                                key=lambda x: -(x[1].get("metrics", {}).get("etv", 0))):
        m = data.get("metrics", {})
        brand = data.get("brand", domain)
        if m:
            print(f"  {brand:<22} {m['total_keywords']:>5,} kw  ETV=${m['etv']:>10,.0f}  "
                  f"#1={m['pos_1']}  Top10={m['pos_1']+m['pos_2_3']+m['pos_4_10']}")
        else:
            print(f"  {brand:<22} ⚠️ {data.get('error', 'no data')}")


if __name__ == "__main__":
    main()
