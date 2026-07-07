#!/usr/bin/env python3
"""
Stage 2.5 — Keyword enrichment via DataForSEO Google Ads Search Volume API.

Reads data/02_keywords.json, queries search_volume / cpc / competition /
competition_index for each unique keyword, saves data/02_keywords_enriched.json.

DataForSEO uses HTTP Basic Auth (not Bearer token).
"""
import json
import math
import os
import re
import sys
import time

import requests
from requests.auth import HTTPBasicAuth
from tqdm import tqdm

import config

DATAFORSEO_BASE = "https://api.dataforseo.com/v3"
BATCH_SIZE = 700        # API supports up to 1 000 per task; 700 is safe headroom
PRICE_PER_TASK = 0.075  # USD — DataForSEO charges per API call, not per keyword


# ── Auth helper ───────────────────────────────────────────────────────────────

def _auth() -> HTTPBasicAuth:
    return HTTPBasicAuth(config.DATAFORSEO_LOGIN, config.DATAFORSEO_PASSWORD)


# ── Balance ───────────────────────────────────────────────────────────────────

def get_balance() -> float | None:
    """Returns money_balance in USD, or None for PAYG/unverified accounts."""
    r = requests.get(
        f"{DATAFORSEO_BASE}/appendix/user_data",
        auth=_auth(),
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()
    sc = data.get("status_code")
    if sc != 20000:
        raise RuntimeError(f"API error {sc}: {data.get('status_message')}")
    result = (data.get("tasks") or [{}])[0].get("result", [{}])[0]
    return result.get("money_balance")   # None on PAYG accounts


# ── Batch fetch ───────────────────────────────────────────────────────────────

def fetch_batch(keywords: list[str]) -> dict[str, dict]:
    """
    Returns {keyword_lower: {search_volume, cpc, competition, competition_index}}.
    Keywords with no DataForSEO result are omitted from the return dict.
    """
    payload = [{
        "keywords": keywords,
        "location_name": "United States",
        "language_name": "English",
    }]
    r = requests.post(
        f"{DATAFORSEO_BASE}/keywords_data/google_ads/search_volume/live",
        auth=_auth(),
        json=payload,
        timeout=120,
    )
    r.raise_for_status()
    data = r.json()

    results: dict[str, dict] = {}
    for task in data.get("tasks", []):
        sc = task.get("status_code")
        if sc != 20000:
            tqdm.write(f"  ⚠  task error {sc}: {task.get('status_message')}")
            continue
        for item in task.get("result", []) or []:
            kw = (item.get("keyword") or "").strip().lower()
            if not kw:
                continue
            results[kw] = {
                "search_volume": item.get("search_volume"),      # int or None
                "cpc": item.get("cpc"),                          # float or None
                "competition": item.get("competition"),          # float 0-1 or None
                "competition_index": item.get("competition_index"),  # int 0-100 or None
            }
    return results


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--yes", "-y", action="store_true",
                        help="Skip confirmation prompt and proceed automatically")
    args = parser.parse_args()

    input_path = os.path.join(config.DATA_DIR, "02_keywords.json")
    output_path = os.path.join(config.DATA_DIR, "02_keywords_enriched.json")

    if not os.path.exists(input_path):
        print("ERROR: 02_keywords.json not found. Run 02_extract.py first.")
        sys.exit(1)

    with open(input_path, encoding="utf-8") as f:
        raw = json.load(f)

    # Collect unique keywords (lowercase) from all articles
    all_keywords: set[str] = set()
    for article in raw:
        for entry in article.get("keywords", []):
            kw = (entry.get("keyword", "") if isinstance(entry, dict) else str(entry)).strip().lower()
            if kw:
                all_keywords.add(kw)

    # DataForSEO rejects batches that contain keywords with special characters
    # (parentheses, %, !, etc.) — filter them out before sending.
    _INVALID_CHARS = re.compile(r"[()[\]{}\%!@#\$\^&\*\+=|\\<>~`]")
    clean_keywords = [k for k in sorted(all_keywords) if not _INVALID_CHARS.search(k)]
    skipped = len(all_keywords) - len(clean_keywords)
    if skipped:
        print(f"  Skipping {skipped} keyword(s) with special characters (parentheses, %, etc.)")

    keywords = clean_keywords
    n = len(keywords)
    n_batches = math.ceil(n / BATCH_SIZE)
    estimated_cost = n_batches * PRICE_PER_TASK

    # Get account balance (only relevant for prepaid accounts)
    print("Connecting to DataForSEO…")
    try:
        balance = get_balance()
        if balance is not None:
            balance_str = f"${balance:.4f}"
            insufficient = balance < estimated_cost
        else:
            balance_str = "N/A (pay-as-you-go account)"
            insufficient = False
    except Exception as e:
        balance = None
        balance_str = f"unavailable ({e})"
        insufficient = False

    print()
    print("─" * 56)
    print("  DataForSEO · Google Ads Search Volume (live)")
    print(f"  Unique keywords : {n}")
    print(f"  Batches         : {n_batches}  (≤{BATCH_SIZE} keywords each)")
    print(f"  Rate            : ${PRICE_PER_TASK:.4f} / API call (per batch)")
    print(f"  Estimated cost  : ${estimated_cost:.4f}")
    print(f"  Available bal.  : {balance_str}")
    if insufficient:
        print("  ⚠  WARNING: balance may be insufficient for this query!")
    print("─" * 56)
    print()

    if args.yes:
        print("Proceeding automatically (--yes).")
    else:
        confirm = input("Proceed with enrichment? [y/n]: ").strip().lower()
        if confirm != "y":
            print("Aborted. No API calls made.")
            sys.exit(0)

    # Run batches
    batches = [keywords[i : i + BATCH_SIZE] for i in range(0, n, BATCH_SIZE)]
    enriched: dict[str, dict] = {}

    for i, batch in enumerate(tqdm(batches, desc="Fetching batches"), start=1):
        tqdm.write(f"  Batch {i}/{len(batches)}: {len(batch)} keywords")
        try:
            results = fetch_batch(batch)
            enriched.update(results)
            tqdm.write(f"    → {len(results)} results returned")
        except Exception as e:
            tqdm.write(f"  ✗  Batch {i} failed: {e}")
        if i < len(batches):
            time.sleep(1)   # polite pause between batches

    # Save
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(enriched, f, ensure_ascii=False, indent=2)

    matched = sum(1 for v in enriched.values() if v.get("search_volume") is not None)
    print(f"\nEnriched: {len(enriched)}/{n} keywords returned, {matched} with search volume data")
    print(f"Saved → {output_path}")


if __name__ == "__main__":
    main()
