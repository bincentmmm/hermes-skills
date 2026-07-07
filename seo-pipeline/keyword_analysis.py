#!/usr/bin/env python3
"""
Generate keyword_analysis.md — strategic keyword intelligence report.
Reads: data/02_keywords_enriched.json, data/03_categories.json
Writes: keyword_analysis.md
"""
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

DATA_DIR = Path("data")
ENRICHED_PATH = DATA_DIR / "02_keywords_enriched.json"
CATEGORIES_PATH = DATA_DIR / "03_categories.json"
OUTPUT_PATH = Path("keyword_analysis.md")

# ── Classification patterns ───────────────────────────────────────────────────

_INFORMATIONAL = re.compile(
    r"\b(what is|how to|definition|meaning|types? of|difference|explain|"
    r"guide|tutorial|introduction|basics|overview|examples?|formula|equation|"
    r"units? of|history|theory|principle|glossary|vs\b|comparison|calculate|"
    r"properties of|characteristics)\b",
    re.IGNORECASE,
)

_NAVIGATIONAL = re.compile(
    r"\b(rheonics|anton.?paar|brookfield|hydramotion|sofraser|marimex|"
    r"intellistone|endress.?hauser|siemens|emerson|mettler)\b",
    re.IGNORECASE,
)

_COMMERCIAL = re.compile(
    r"\b(industrial|inline|in-line|in line|on-line|online|process|continuous|"
    r"real.?time|monitoring|control|measurement|sensor|meter|meters|analyzer|"
    r"analyser|equipment|system|solution|testing|application|calibration|"
    r"certification|optimization|detection|manufacturer|supplier|buy|price|"
    r"cost|quote|purchase|specification|installation|integration|plant|"
    r"production|manufacturing|refinery|drilling|extrusion|slurry)\b",
    re.IGNORECASE,
)

# Strong: keyword directly implies a viscosity measurement instrument or service
_STRONG = re.compile(
    r"\b(viscometer|viscometers|viscometry|viscometric)\b|"
    r"\bviscosity\b.{0,35}\b(measurement|control|monitoring|sensor|meter|meters|"
    r"inline|in-line|in line|on-?line|process|industrial|analyzer|analyser|"
    r"testing|instrument|equipment|data|system|device)\b|"
    r"\b(inline|in-line|in line|on-?line|process|industrial)\b.{0,35}\bviscosity\b|"
    r"\b(torsional|vibrational|rotational|capillary|falling.?ball)\b.{0,25}\b(viscometer|viscosity)\b",
    re.IGNORECASE,
)

# Off-topic exact list (even if they match viscosity patterns, they are not buyer intent)
_OFF_TOPIC_EXACT = {
    "poise", "viscosity definition", "what is viscosity", "viscosity units",
    "units of viscosity", "viscosity formula", "non-newtonian fluids",
    "kinematic viscosity", "dynamic viscosity", "poiseuille's equation viscosity",
    "factors affecting viscosity", "viscosity temperature effect",
    "fluid viscosity", "data center cooling systems",
    "what is viscosity index", "viscosity index definition",
}

# Navigational (competitor brand names)
_COMPETITOR_EXACT = {
    "rheonics viscometer", "hydramotion viscometer",
    "sofraser viscometer", "sofraser inline viscometer",
    "anton paar viscometer", "anton paar viscometer price",
    "brookfield lv viscometer",
}

# Weak relevance: industry applications where viscosity matters, or general viscosity concepts
_WEAK = re.compile(
    r"\b(viscosity|viscous|rheology|rheological|newtonian|non.?newtonian|"
    r"fluid dynamics|shear|kinematic|flow behavior|flow curve|thixotropic)\b|"
    r"\b(oil|gas|crude|petroleum|petrochemical|refin|chemical|polymer|"
    r"food|beverage|pharma|pharmaceutical|cosmetic|personal care|"
    r"coatings?|paint|ink|printing|adhesive|lubricant|ceramic|battery|"
    r"water treatment|wastewater|extrusion|automotive|semiconductor|"
    r"coolant|slurry|emulsion|paste|grease|resin|epoxy|silicone)\b",
    re.IGNORECASE,
)


def classify_intent(kw: str) -> str:
    if _NAVIGATIONAL.search(kw):
        return "navigational"
    is_info = bool(_INFORMATIONAL.search(kw))
    is_comm = bool(_COMMERCIAL.search(kw))
    if is_info and is_comm:
        return "mixed"
    if is_info:
        return "informational"
    if is_comm:
        return "commercial"
    return "mixed"


def classify_relevance(kw: str) -> str:
    kw_l = kw.lower().strip()
    if kw_l in _COMPETITOR_EXACT:
        return "navigational"
    if kw_l in _OFF_TOPIC_EXACT:
        return "off-topic"
    if _STRONG.search(kw):
        return "strong"
    if _WEAK.search(kw):
        return "weak"
    return "off-topic"


# ── Helpers ───────────────────────────────────────────────────────────────────

def ci_label(ci) -> str:
    if ci is None:
        return "—"
    if ci <= 20:
        return f"{ci} (low)"
    if ci <= 60:
        return f"{ci} (med)"
    return f"{ci} (high)"


def intent_emoji(intent: str) -> str:
    return {"commercial": "💰", "informational": "📚", "navigational": "🔗", "mixed": "🔀"}.get(intent, "")


def rel_emoji(rel: str) -> str:
    return {"strong": "🟢", "weak": "🟡", "off-topic": "🔴", "navigational": "⚪"}.get(rel, "")


def buyer_score(r: dict) -> float:
    """Composite score: commercial potential for industrial buyers."""
    sv  = r["search_volume"] or 0
    ci  = r["competition_index"] if r["competition_index"] is not None else 50
    cpc = r["cpc"] or 0.0
    intent_w  = {"commercial": 1.5, "mixed": 1.0, "informational": 0.2, "navigational": 0.1}
    rel_w     = {"strong": 2.0, "weak": 0.8, "off-topic": 0.0, "navigational": 0.3}
    opp = sv / (ci / 100 + 0.05)       # volume / competition
    cpc_bonus = min(cpc / 10, 1.0)     # high CPC signals real commercial intent
    return opp * intent_w.get(r["intent"], 1.0) * rel_w.get(r["relevance"], 0.5) * (1 + cpc_bonus)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    enriched   = json.load(open(ENRICHED_PATH))
    categories = json.load(open(CATEGORIES_PATH))

    # Reverse map: keyword → primary category
    kw_to_cat: dict[str, str] = {}
    for cat, kws in categories.items():
        for kw in kws:
            kw_to_cat.setdefault(kw.lower(), cat)

    # Build full record list
    records = []
    for kw, data in enriched.items():
        sv  = data.get("search_volume") or 0
        cpc = data.get("cpc") or 0.0
        ci  = data.get("competition_index")
        cat = kw_to_cat.get(kw, "—")
        intent    = classify_intent(kw)
        relevance = classify_relevance(kw)
        records.append({
            "keyword":          kw,
            "search_volume":    sv,
            "cpc":              cpc,
            "competition_index": ci,
            "category":         cat,
            "intent":           intent,
            "relevance":        relevance,
        })

    records_by_sv    = sorted(records, key=lambda r: r["search_volume"], reverse=True)
    records_by_score = sorted(records, key=buyer_score, reverse=True)
    top50            = records_by_sv[:50]

    # Gold mine: commercial/mixed + strong + meaningful SV + non-competitor
    gold = [
        r for r in records
        if r["search_volume"] >= 50
        and r["intent"] in ("commercial", "mixed")
        and r["relevance"] == "strong"
        and r["relevance"] != "navigational"
    ]
    gold = sorted(gold, key=buyer_score, reverse=True)[:10]

    # Category stats
    cat_stats: dict[str, dict] = {}
    for cat, kws in categories.items():
        total_sv, cpcs, strong_high_sv, kw_count = 0, [], 0, 0
        for kw in kws:
            kw_l = kw.lower()
            d = enriched.get(kw_l, {})
            sv  = d.get("search_volume") or 0
            cpc = d.get("cpc") or 0.0
            rel = classify_relevance(kw_l)
            total_sv += sv
            if cpc > 0:
                cpcs.append(cpc)
            if rel == "strong" and sv >= 50:
                strong_high_sv += 1
            kw_count += 1
        cat_stats[cat] = {
            "total_sv":       total_sv,
            "avg_cpc":        sum(cpcs) / len(cpcs) if cpcs else 0.0,
            "strong_kws":     strong_high_sv,
            "total_kws":      kw_count,
        }

    # Category verdict
    def cat_verdict(s: dict) -> str:
        if s["total_sv"] >= 5000 or s["strong_kws"] >= 3:
            return "🔥 High"
        if s["total_sv"] >= 1000 or s["strong_kws"] >= 1:
            return "✅ Medium"
        return "⚠️ Low"

    cats_ranked = sorted(cat_stats.items(),
                         key=lambda x: x[1]["total_sv"] + x[1]["strong_kws"] * 2000,
                         reverse=True)

    # ── Build report ──────────────────────────────────────────────────────────
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        f"# Keyword Analysis Report — {now}",
        "",
        "> **Purpose:** Assess 940 enriched keywords before bulk blog generation.",
        "> Audience: industrial B2B buyers of inline viscometers (process engineers, procurement).",
        "",
        "---",
        "",
    ]

    # ── Section 1: Top 50 ─────────────────────────────────────────────────────
    lines += [
        "## 1. Top 50 Keywords by Search Volume",
        "",
        "Legend — Intent: 💰 commercial · 📚 informational · 🔀 mixed · 🔗 navigational  ",
        "Relevance: 🟢 strong · 🟡 weak · 🔴 off-topic · ⚪ competitor",
        "",
        "| # | Keyword | SV/mo | CPC | CI | Category | Intent | Relevance |",
        "|--:|---------|------:|----:|:---|----------|:------:|:---------:|",
    ]
    for i, r in enumerate(top50, 1):
        ci_str  = ci_label(r["competition_index"])
        cpc_str = f"${r['cpc']:.2f}" if r["cpc"] else "—"
        lines.append(
            f"| {i} | {r['keyword']} | {r['search_volume']:,} | {cpc_str} | {ci_str} "
            f"| {r['category']} | {intent_emoji(r['intent'])} {r['intent']} "
            f"| {rel_emoji(r['relevance'])} {r['relevance']} |"
        )
    lines.append("")

    # ── Section 2: Filter rules ───────────────────────────────────────────────
    lines += [
        "## 2. Recommended Filter Rules",
        "",
        "### ❌ Filter OUT (do not write or deprioritize heavily)",
        "",
        "| Rule | Rationale | Example keywords |",
        "|------|-----------|-----------------|",
        "| `informational + off-topic` | Target audience is students, not buyers. "
        "Zero CPC confirms no commercial intent. | viscosity definition (33K SV, CPC $0), "
        "what is viscosity (9.9K, $0), units of viscosity (6.6K, $0.37) |",
        "| `informational + weak` | Concepts researched in academic contexts. "
        "High volume but zero buyer intent. | non-newtonian fluids (14.8K, $0), "
        "kinematic viscosity (3.6K, $0), dynamic viscosity (2.4K, $0) |",
        "| `off-topic` regardless of intent | Not related to viscosity measurement instruments. "
        "| poise (40.5K), injection molding (22.2K), data center cooling (2.9K) |",
        "| `navigational` (competitor brands) | Searching for a competitor — "
        "zero win probability. | rheonics viscometer, brookfield lv viscometer |",
        "",
        "### ✅ Write / Prioritize",
        "",
        "| Rule | Rationale | Example keywords |",
        "|------|-----------|-----------------|",
        "| `commercial + strong` | Direct buyer intent for the exact product we sell. "
        "High CPC confirms real competition for these buyers. "
        "| inline viscometer ($6.23 CPC), viscosity measurement ($5.54), "
        "viscosity sensor ($5.14) |",
        "| `commercial + weak` (industry application) | High-volume application terms. "
        "Write as 'viscosity control in [industry]' — capture buyers at awareness stage. "
        "| water treatment (14.8K), wastewater treatment (8.1K), "
        "cosmetic manufacturing (6.6K), food processing (5.4K) |",
        "| `mixed + strong` | Could be buyer OR researcher — worth writing if CPC > $2. "
        "| viscosity measurement ($5.54 CPC, SV 590), how to measure viscosity ($2.97 CPC) |",
        "",
        "### ⚠️ Write with caution",
        "",
        "| Rule | Rationale |",
        "|------|-----------|",
        "| `informational + strong` with CPC > $1 | Some informational queries "
        "(e.g., 'how to measure viscosity') attract engineers early in their research. "
        "Write educational content that leads to product comparison. |",
        "| `CI = 100` keywords | Maximum competition (viscometer, inline viscometer). "
        "Only worth targeting with highly specific long-tail angles. |",
        "",
    ]

    # ── Section 3: Category analysis ─────────────────────────────────────────
    lines += [
        "## 3. Category Analysis",
        "",
        "| Category | Total SV/mo | Avg CPC | Strong kws (SV≥50) | Verdict |",
        "|----------|------------:|-------:|-------------------:|---------|",
    ]
    for cat, s in cats_ranked:
        cpc_str = f"${s['avg_cpc']:.2f}" if s["avg_cpc"] else "—"
        lines.append(
            f"| {cat} | {s['total_sv']:,} | {cpc_str} "
            f"| {s['strong_kws']} | {cat_verdict(s)} |"
        )
    lines += [
        "",
        "**Key observations:**",
        "",
    ]

    top3_cats = [cat for cat, _ in cats_ranked[:3]]
    bottom3_cats = [cat for cat, _ in cats_ranked[-3:]]

    # Compute some quick stats for narrative
    oil_gas = cat_stats.get("Oil and Gas", {})
    chem = cat_stats.get("Chemical and Polymer", {})
    food = cat_stats.get("Food and Beverage", {})
    visc_tech = cat_stats.get("Viscometer Technology and Certification", {})
    industrial = cat_stats.get("Industrial Process Control", {})

    lines += [
        f"- **{top3_cats[0]}** ranks #1 by total SV — but much of that volume comes "
        f"from broad application terms (water treatment, food processing), not viscometry queries.",
        "- **Oil and Gas** and **Chemical and Polymer** have the highest average CPC, "
        "meaning buyers in these sectors spend real money on instrumentation. "
        "Write fewer but more technically precise posts for these categories.",
        "- **Viscometer Technology and Certification** has low total SV but the "
        "strongest commercial intent (engineers actively comparing products). "
        "Don't ignore it — the buyer is already qualified.",
        "- **Wastewater and Water Treatment** and **Ceramics, Glaze, and Construction** "
        "have low strong-keyword counts — application volume exists but "
        "it's not viscosity-instrument-specific traffic.",
        "",
    ]

    # ── Section 4: Gold mine keywords ────────────────────────────────────────
    lines += [
        "## 4. Top 10 Gold Mine Keywords",
        "",
        "> Criteria: SV ≥ 50 · commercial or mixed intent · strong relevance to inline viscometry · "
        "ranked by buyer opportunity score (volume / competition × CPC bonus)",
        "",
        "| # | Keyword | SV/mo | CPC | CI | Category | Why it's a gold mine |",
        "|--:|---------|------:|----:|:---|----------|----------------------|",
    ]

    if gold:
        for i, r in enumerate(gold, 1):
            ci_str  = ci_label(r["competition_index"])
            cpc_str = f"${r['cpc']:.2f}" if r["cpc"] else "—"
            # Build a short reason
            ci_val = r["competition_index"] or 50
            if ci_val <= 20:
                why = "Low competition, real buyers, specific enough to win"
            elif ci_val <= 50:
                why = "Medium competition, strong commercial intent, CPC confirms buyer traffic"
            else:
                why = "High competition but high CPC — write niche long-tail angles to rank"
            lines.append(
                f"| {i} | **{r['keyword']}** | {r['search_volume']:,} | {cpc_str} "
                f"| {ci_str} | {r['category']} | {why} |"
            )
    else:
        lines.append("| — | No keywords meet all criteria at SV≥50. See caution list below. | | | | | |")

    lines += [
        "",
        "**Notable near-misses** (SV < 50 but high commercial value — include as secondary keywords):",
        "",
    ]
    near_miss = [
        r for r in records
        if 0 < r["search_volume"] < 50
        and r["intent"] in ("commercial", "mixed")
        and r["relevance"] == "strong"
        and (r["cpc"] or 0) > 2.0
    ]
    near_miss = sorted(near_miss, key=lambda r: r["cpc"], reverse=True)[:8]
    for r in near_miss:
        lines.append(
            f"- **{r['keyword']}** — SV {r['search_volume']}, "
            f"CPC ${r['cpc']:.2f}, CI {r['competition_index'] or '—'}"
        )
    lines.append("")

    # ── Section 5: Final recommendations ─────────────────────────────────────
    lines += [
        "## 5. Final Recommendations",
        "",
        "### The core problem with this keyword set",
        "",
        "The highest-volume keywords in this niche are **definitional/educational** "
        "(\"viscosity definition\" 33K, \"what is viscosity\" 9.9K). "
        "These are written by students, not process engineers buying $5,000 instruments. "
        "The real buyer-intent keywords are very low-volume by nature — "
        "this is a B2B industrial niche with small total addressable search volume.",
        "",
        "The right SEO strategy is **two-layer**:",
        "1. **Top-of-funnel**: Application-context posts (e.g. 'viscosity control in food processing') "
        "that capture broad industry traffic and funnel it toward the product.",
        "2. **Bottom-of-funnel**: Product-specific posts (e.g. 'inline viscometer for crude oil') "
        "that have low SV but capture buyers who are ready to specify.",
        "",
        "### Recommended priority categories (write first)",
        "",
    ]

    # Build category-specific recommendations
    category_recs = [
        {
            "cat": "Oil and Gas",
            "why": "Highest avg CPC in the dataset — these buyers have budget. "
                   "Keywords like 'crude oil viscosity measurement', 'drilling fluid viscometer', "
                   "'heavy fuel oil viscosity' are low-competition and highly specific.",
            "angle": "Write 2–3 posts: inline viscosity in crude blending, "
                     "drilling fluid monitoring, heavy fuel oil handling.",
        },
        {
            "cat": "Chemical and Polymer",
            "why": "Polymer viscosity measurement is technically demanding — "
                   "buyers need specialized instruments (the PMX). "
                   "Keywords like 'polymer viscosity measurement' and 'viscosity control' "
                   "have CPC > $4, confirming commercial traffic.",
            "angle": "Write posts on: polymerization viscosity monitoring, "
                     "extrusion viscosity control, resin viscosity measurement.",
        },
        {
            "cat": "Food and Beverage",
            "why": "High total SV (food processing 5.4K, cosmetic manufacturing 6.6K). "
                   "Sanitary certification is a key differentiator — "
                   "write content that leads with that.",
            "angle": "Write posts on: viscosity in food manufacturing, "
                     "inline viscosity for sauce/beverage production.",
        },
        {
            "cat": "Viscometer Technology and Certification",
            "why": "The buyer is already product-aware — this is bottom-of-funnel. "
                   "Keywords like 'inline viscometer' ($6.23 CPC, CI=100) and "
                   "'viscosity measurement' ($5.54 CPC, CI=50) bring qualified traffic. "
                   "High CI means you need technically superior content.",
            "angle": "Write comparison posts, certification guides (ATEX/EHEDG), "
                     "and 'how to select a process viscometer'.",
        },
        {
            "cat": "Paints, Coatings, and Inks",
            "why": "Gravure printing (4.4K SV) and paint viscosity are well-established "
                   "use cases. 'Paint viscosity meter' and 'ink viscosity measurement' "
                   "have non-zero SV with meaningful CPC.",
            "angle": "Focus on quality control angle: consistency, waste reduction, "
                     "inline measurement vs. offline cup methods.",
        },
    ]

    for i, rec in enumerate(category_recs, 1):
        lines += [
            f"#### {i}. {rec['cat']}",
            "",
            f"**Why:** {rec['why']}",
            "",
            f"**Content angle:** {rec['angle']}",
            "",
        ]

    lines += [
        "### Keywords to target in each priority category",
        "",
        "| Category | Primary keyword | Secondary keywords |",
        "|----------|----------------|--------------------|",
        "| Oil and Gas | drilling fluid viscometer · crude oil viscosity | "
        "heavy fuel oil viscosity, oil viscosity meter, process viscometer |",
        "| Chemical and Polymer | polymer viscosity measurement · viscosity control | "
        "viscosity testing equipment, process viscosity, inline viscosity sensor |",
        "| Food and Beverage | food viscosity measurement · inline viscosity | "
        "food processing, cosmetic manufacturing, viscosity in food industry |",
        "| Viscometer Technology | inline viscometer · viscosity measurement | "
        "viscosity sensor, how to measure viscosity, viscosity measurement device |",
        "| Paints, Coatings, Inks | paint viscosity meter · gravure printing | "
        "ink viscosity measurement, coating viscometer, ink viscosity |",
        "",
        "### What NOT to write (based on this data)",
        "",
        "- ❌ Pure definition posts: 'What Is Viscosity?' — 9.9K SV, $0 CPC, "
        "100% student traffic, zero commercial value",
        "- ❌ General industry posts without viscosity angle: "
        "'Water Treatment Best Practices' — won't rank for viscometer buyers",
        "- ❌ Competitor product pages: never target brand-name keywords "
        "(rheonics, anton paar) — these are navigational and you can't win",
        "- ❌ Pure academic/engineering concepts: non-newtonian fluid theory, "
        "Stokes' law, Hagen-Poiseuille — wrong audience",
        "",
        "---",
        "",
        f"*Report generated: {now} · "
        f"Source: data/02_keywords_enriched.json ({len(enriched)} keywords)*",
    ]

    OUTPUT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Report written → {OUTPUT_PATH}")
    print(f"  Top 50 analyzed · {len(gold)} gold mine keywords · "
          f"{len(category_recs)} priority categories recommended")


if __name__ == "__main__":
    main()
