#!/usr/bin/env python3
"""
One-command pipeline: crawl → extract → enrich → categorize → generate → factcheck

Usage:
  python run_pipeline.py                       # skip cached steps automatically
  python run_pipeline.py --force               # re-run steps 01/02/03/2.5
  python run_pipeline.py --category "Oil and Gas" --count 1
  python run_pipeline.py --skip-enrich         # skip step 2.5 even if enriched file is missing
"""
import argparse
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

import requests

# ── Constants ─────────────────────────────────────────────────────────────────

BASE_DIR = Path(__file__).parent.resolve()
BLOGS_DIR = BASE_DIR / "blogs"
READY_DIR = BLOGS_DIR / "ready"
DRAFT_DIR = BLOGS_DIR / "drafts"
REPORT_PATH = BASE_DIR / "pipeline_report.md"

STEP_OUTPUTS = {
    "01":  BASE_DIR / "data" / "01_articles.json",
    "02":  BASE_DIR / "data" / "02_keywords.json",
    "2.5": BASE_DIR / "data" / "02_keywords_enriched.json",
    "03":  BASE_DIR / "data" / "03_categories.json",
    "02b": BASE_DIR / "data" / "entities.json",
    "03b": BASE_DIR / "data" / "competitor_matrix.json",
}

UUID_RE = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
    re.IGNORECASE,
)
MD_URL_RE = re.compile(r"\[([^\]]*)\]\((https?://[^)]+)\)")


# ── Enriched keyword data (loaded once, used for SV reporting) ─────────────────

def load_enriched() -> dict:
    p = STEP_OUTPUTS["2.5"]
    if p.exists():
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {}


def blog_search_volume(text: str, enriched: dict) -> int:
    """Sum search_volume for all keywords listed in the blog's 'tags' frontmatter."""
    tags_m = re.search(r"^tags:\s*(\[.*?\])", text, re.MULTILINE)
    if not tags_m:
        return 0
    try:
        tags = json.loads(tags_m.group(1))
    except json.JSONDecodeError:
        return 0
    total = 0
    for kw in tags:
        sv = enriched.get(kw.lower(), {}).get("search_volume") or 0
        total += sv
    return total


# ── Step runner ───────────────────────────────────────────────────────────────

def run_step(script_name: str, step_key: str, force: bool,
             extra_args: list = None, interactive: bool = False) -> bool:
    """
    interactive=True  → inherit the parent's stdin (used for steps with cost confirmations).
    interactive=False → pipe "n\\n" to suppress all "Continue? [y/n]" prompts.
    """
    script = BASE_DIR / script_name
    output = STEP_OUTPUTS.get(step_key)
    if output and output.exists() and not force:
        print(f"  ↷  {script_name}: skipped ({output.name} exists)")
        return True
    print(f"  ▶  {script_name}: running...")
    cmd = [sys.executable, str(script)] + (extra_args or [])
    if interactive:
        result = subprocess.run(cmd, cwd=BASE_DIR)
    else:
        result = subprocess.run(cmd, input="n\n", text=True, cwd=BASE_DIR)
    if result.returncode != 0:
        print(f"  ✗  {script_name} exited with code {result.returncode}")
        return False
    return True


# ── URL checks ────────────────────────────────────────────────────────────────

def check_url(url: str) -> tuple[bool, str]:
    """Returns (ok, reason). ok=False → flagged."""
    if UUID_RE.search(url):
        return False, "UUID-style path — likely fabricated"
    try:
        r = requests.get(
            url, timeout=10, allow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (compatible; pipeline-factcheck/1.0)"},
        )
        if r.status_code == 200:
            return True, "OK"
        return False, f"HTTP {r.status_code}"
    except requests.exceptions.Timeout:
        return False, "Timeout"
    except Exception as e:
        return False, f"Error: {type(e).__name__}"


# ── Product parameter checks ──────────────────────────────────────────────────

def check_product_params(text: str) -> list[str]:
    # Strip YAML frontmatter and HTML comment blocks (JSON-LD etc.) before scanning.
    # Both are metadata zones that repeat specs without prose context — would cause false
    # positives on every blog that mentions extreme-tier values in its meta description.
    body = re.sub(r"^---\s*\n.*?\n---\s*\n", "", text, count=1, flags=re.DOTALL)
    body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)

    issues = []
    window = 800  # covers tables up to ~10 rows (~640 chars from PMX header to extreme row)

    for m in re.finditer(r"40\s*MPa|400\s*bar", body, re.IGNORECASE):
        ctx = body[max(0, m.start() - window): m.end() + window]
        if not re.search(r"PMX", ctx, re.IGNORECASE):
            snippet = ctx.strip().replace("\n", " ")[:140]
            issues.append(f"「{m.group()}」without PMX qualifier — context: …{snippet}…")

    for m in re.finditer(r"400\s*°C|400\s*degrees?\s*C", body, re.IGNORECASE):
        ctx = body[max(0, m.start() - window): m.end() + window]
        if not re.search(r"high|option|PMX|tier|extreme", ctx, re.IGNORECASE):
            snippet = ctx.strip().replace("\n", " ")[:140]
            issues.append(f"「{m.group()}」without tier qualifier — context: …{snippet}…")

    return issues


# ── Per-blog factcheck ────────────────────────────────────────────────────────

def factcheck_blog(md_path: Path) -> dict:
    text = md_path.read_text(encoding="utf-8")
    param_issues = check_product_params(text)

    urls = [
        (anchor, url)
        for anchor, url in MD_URL_RE.findall(text)
        if "intellistone-sci.com" not in url
    ]

    suspicious_urls, failed_urls = [], []

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(check_url, url): (anchor, url) for anchor, url in urls}
        for future in as_completed(futures):
            anchor, url = futures[future]
            ok, reason = future.result()
            if not ok:
                entry = {"url": url, "anchor": anchor, "reason": reason}
                if "UUID" in reason or "fabricated" in reason:
                    suspicious_urls.append(entry)
                else:
                    failed_urls.append(entry)

    return {
        "param_issues": param_issues,
        "suspicious_urls": suspicious_urls,
        "failed_urls": failed_urls,
    }


def is_flagged(fc: dict) -> bool:
    return bool(fc["param_issues"] or fc["suspicious_urls"] or fc["failed_urls"])


# ── Blog routing ──────────────────────────────────────────────────────────────

def route_blog(md_path: Path, flagged: bool) -> Path:
    dest_dir = DRAFT_DIR if flagged else READY_DIR
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / md_path.name
    md_path.rename(dest)
    return dest


# ── Report generation ─────────────────────────────────────────────────────────

def write_report(results: list[dict], step_log: list[str]) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    ready  = [r for r in results if r.get("status") == "ready"]
    drafts = [r for r in results if r.get("status") == "draft"]
    errors = [r for r in results if r.get("status") == "error"]

    lines = [f"# Pipeline Report — {now}", "", "## Summary", ""]
    for s in step_log:
        lines.append(f"- {s}")
    lines += [
        f"- Blogs generated: {len(results)}",
        f"- ✅ Ready: {len(ready)} → `blogs/ready/`",
        f"- ⚠️ Draft (needs review): {len(drafts)} → `blogs/drafts/`",
    ]
    if errors:
        lines.append(f"- ✗ Generation errors: {len(errors)}")
    lines.append("")

    # ── Ready table ──────────────────────────────────────────────────────────
    if ready:
        has_sv = any(r.get("search_volume_total") for r in ready)
        if has_sv:
            lines += [
                "## ✅ Ready Blogs",
                "",
                "| # | Title | Category | SV/mo | File |",
                "|---|-------|----------|------:|------|",
            ]
            for i, r in enumerate(ready, 1):
                sv = r.get("search_volume_total") or 0
                sv_str = f"{sv:,}" if sv else "—"
                lines.append(
                    f"| {i} | {r.get('title','—')} | {r.get('category','—')} "
                    f"| {sv_str} | `{r.get('path','—')}` |"
                )
        else:
            lines += [
                "## ✅ Ready Blogs",
                "",
                "| # | Title | Category | File |",
                "|---|-------|----------|------|",
            ]
            for i, r in enumerate(ready, 1):
                lines.append(
                    f"| {i} | {r.get('title','—')} | {r.get('category','—')} "
                    f"| `{r.get('path','—')}` |"
                )
        lines.append("")

    # ── Draft section ─────────────────────────────────────────────────────────
    if drafts:
        lines += ["## ⚠️ Draft Blogs — Needs Human Review", ""]
        for i, r in enumerate(drafts, 1):
            sv = r.get("search_volume_total") or 0
            sv_line = f"  \n**Targeted SV/mo:** {sv:,}" if sv else ""
            lines += [
                f"### {i}. {r.get('title', r.get('category', 'Unknown'))}",
                "",
                f"**File:** `{r.get('path','—')}`  ",
                f"**Category:** {r.get('category','—')}" + sv_line,
                "",
            ]
            fc = r.get("factcheck", {})
            if fc.get("param_issues"):
                lines += ["#### 🔴 Product Parameter Issues", ""]
                for issue in fc["param_issues"]:
                    lines.append(f"- {issue}")
                lines.append("")
            if fc.get("suspicious_urls"):
                lines += ["#### 🔴 Suspicious URLs (UUID-style / likely fabricated)", ""]
                for u in fc["suspicious_urls"]:
                    lines.append(
                        f"- `{u['url']}`  \n  anchor: \"{u['anchor']}\" — {u['reason']}"
                    )
                lines.append("")
            if fc.get("failed_urls"):
                lines += ["#### 🔴 Failed URLs (unreachable / HTTP error)", ""]
                for u in fc["failed_urls"]:
                    lines.append(
                        f"- `{u['url']}`  \n  anchor: \"{u['anchor']}\" — {u['reason']}"
                    )
                lines.append("")

    if errors:
        lines += ["## ✗ Generation Errors", ""]
        for r in errors:
            lines.append(f"- **{r.get('category','?')}**: {r.get('error','?')}")
        lines.append("")

    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nReport written → {REPORT_PATH}")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Run the full SEO blog pipeline.")
    parser.add_argument("--force", action="store_true",
                        help="Re-run steps 01/02/2.5/03 even if output files exist")
    parser.add_argument("--count", type=int, default=None,
                        help="Limit number of blogs generated (forwarded to 04_generate.py)")
    parser.add_argument("--category", type=str, default=None,
                        help="Generate for one category only (forwarded to 04_generate.py)")
    parser.add_argument("--skip-enrich", action="store_true",
                        help="Skip step 2.5 even if 02_keywords_enriched.json is missing")
    args = parser.parse_args()

    os.chdir(BASE_DIR)
    BLOGS_DIR.mkdir(exist_ok=True)

    step_log = []

    # ── Step 01: Crawl ────────────────────────────────────────────────────────
    print("\n── Step 01: Crawl ──────────────────────────────────────────────")
    cached_01 = STEP_OUTPUTS["01"].exists() and not args.force
    if not run_step("01_crawl.py", "01", args.force):
        sys.exit(1)
    step_log.append(f"Step 01 (crawl): {'skipped (cached)' if cached_01 else 're-run'}")

    # ── Step 02: Extract ──────────────────────────────────────────────────────
    print("\n── Step 02: Extract ────────────────────────────────────────────")
    cached_02 = STEP_OUTPUTS["02"].exists() and not args.force
    if not run_step("02_extract.py", "02", args.force):
        sys.exit(1)
    step_log.append(f"Step 02 (extract): {'skipped (cached)' if cached_02 else 're-run'}")

    # ── Step 2.5: Keyword Enrichment (interactive — user confirms cost) ───────
    print("\n── Step 2.5: Keyword Enrichment (DataForSEO) ───────────────────")
    enriched_exists = STEP_OUTPUTS["2.5"].exists()
    if args.skip_enrich:
        print("  ↷  02_5_enrich.py: skipped (--skip-enrich)")
        step_log.append("Step 2.5 (enrich): skipped (--skip-enrich)")
    elif enriched_exists and not args.force:
        print(f"  ↷  02_5_enrich.py: skipped ({STEP_OUTPUTS['2.5'].name} exists)")
        step_log.append("Step 2.5 (enrich): skipped (cached)")
    else:
        # interactive=True so the user sees the cost estimate and can type y/n
        ok = run_step("02_5_enrich.py", "2.5", force=True, interactive=True)
        if ok and STEP_OUTPUTS["2.5"].exists():
            step_log.append("Step 2.5 (enrich): completed")
        else:
            print("  ⚠  Enrichment skipped or aborted — continuing without it")
            step_log.append("Step 2.5 (enrich): aborted or failed — keyword scoring disabled")

    # ── Step 03: Categorize ───────────────────────────────────────────────────
    print("\n── Step 03: Categorize ─────────────────────────────────────────")
    cached_03 = STEP_OUTPUTS["03"].exists() and not args.force
    if not run_step("03_categorize.py", "03", args.force):
        sys.exit(1)
    step_log.append(f"Step 03 (categorize): {'skipped (cached)' if cached_03 else 're-run'}")

    # ── Step 02b: Entity extraction ───────────────────────────────────────────
    print("\n── Step 02b: Entity extraction ─────────────────────────────────")
    cached_02b = STEP_OUTPUTS["02b"].exists() and not args.force
    if not run_step("02b_entities.py", "02b", args.force):
        sys.exit(1)
    step_log.append(f"Step 02b (entities): {'skipped (cached)' if cached_02b else 're-run'}")

    # ── Step 03b: Co-occurrence analysis ──────────────────────────────────────
    print("\n── Step 03b: Co-occurrence analysis ────────────────────────────")
    cached_03b = STEP_OUTPUTS["03b"].exists() and not args.force
    if not run_step("03b_analyze.py", "03b", args.force):
        sys.exit(1)
    step_log.append(f"Step 03b (analyze): {'skipped (cached)' if cached_03b else 're-run'}")

    # ── Step 04: Generate ─────────────────────────────────────────────────────
    print("\n── Step 04: Generate blogs ─────────────────────────────────────")
    before = set(BLOGS_DIR.glob("*.md"))

    gen_args = []
    if args.count:
        gen_args += ["--count", str(args.count)]
    if args.category:
        gen_args += ["--category", args.category]

    if not run_step("04_generate.py", "04", force=True, extra_args=gen_args):
        sys.exit(1)

    after = set(BLOGS_DIR.glob("*.md"))
    new_blogs = sorted(after - before)
    print(f"\n  {len(new_blogs)} new blog(s) generated.")
    step_log.append(f"Step 04 (generate): {len(new_blogs)} blog(s) generated")

    # ── Factcheck + route ─────────────────────────────────────────────────────
    print("\n── Factcheck ───────────────────────────────────────────────────")
    enriched = load_enriched()
    results = []

    for md_path in new_blogs:
        print(f"  🔍 {md_path.name}")
        fc = factcheck_blog(md_path)
        flagged = is_flagged(fc)
        dest = route_blog(md_path, flagged)
        status = "draft" if flagged else "ready"
        label = "⚠️  DRAFT" if flagged else "✅ READY"

        text = dest.read_text(encoding="utf-8")
        title_m = re.search(r'^title:\s*"?([^"\n]+)"?', text, re.MULTILINE)
        title = title_m.group(1).strip() if title_m else md_path.stem
        category_m = re.search(r'^category:\s*"?([^"\n]+)"?', text, re.MULTILINE)
        category = category_m.group(1).strip() if category_m else "—"

        sv_total = blog_search_volume(text, enriched)
        sv_label = f" | SV/mo: {sv_total:,}" if sv_total else ""

        issue_count = (
            len(fc["param_issues"]) + len(fc["suspicious_urls"]) + len(fc["failed_urls"])
        )
        print(f"     {label} — {issue_count} issue(s){sv_label} → {dest.relative_to(BASE_DIR)}")

        results.append({
            "category": category,
            "title": title,
            "path": str(dest.relative_to(BASE_DIR)),
            "status": status,
            "factcheck": fc,
            "search_volume_total": sv_total,
        })

    # ── Step 06: Word competitor dossiers ─────────────────────────────────────
    print("\n── Step 06: Competitor dossiers (Word) ─────────────────────────")
    if STEP_OUTPUTS["03b"].exists():
        run_step("06_report.py", "06", force=True)
        step_log.append("Step 06 (dossiers): generated → reports/")
    else:
        step_log.append("Step 06 (dossiers): skipped (no matrix)")

    # ── Report ────────────────────────────────────────────────────────────────
    write_report(results, step_log)

    ready_n = sum(1 for r in results if r["status"] == "ready")
    draft_n = sum(1 for r in results if r["status"] == "draft")
    print(f"\n✅ Ready: {ready_n}   ⚠️ Draft: {draft_n}")
    print(f"Report: {REPORT_PATH}")


if __name__ == "__main__":
    main()
