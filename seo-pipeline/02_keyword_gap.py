#!/usr/bin/env python3
"""
Stage 2 — 关键词缺口分析
读取 competitor_seo.json，交叉对比各竞品关键词排名，找出：
  - IntelliStone 未覆盖的高价值关键词
  - 各竞品的独特关键词优势
  - 行业×技术词 交叉共现矩阵
输出: data/keyword_gap.json
"""

import json
import os
import re
import sys
from collections import Counter, defaultdict

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")

# ── 行业关键词映射 ──────────────────────────────────────────────────────────────

INDUSTRY_PATTERNS = [
    (r"\b(?:petrochemical|oil\s*(?:and|\&)\s*gas|refinery|refining|crude\s*oil)\w*", "石化/油气"),
    (r"\b(?:food|beverage|dairy|cheese|milk|brew|beer)\w*", "食品饮料"),
    (r"\b(?:pharma|drug|medicine|medical|biotech|biolog)\w*", "制药/生物技术"),
    (r"\b(?:coating|paint|ink|adhesive|sealant)\w*", "涂料/粘合剂"),
    (r"\b(?:polymer|plastic|resin|polyurethane|polyolefin)\w*", "聚合物/塑料"),
    (r"\b(?:paper|pulp|cardboard|packaging)\w*", "造纸/包装"),
    (r"\b(?:mining|mineral|ore|slurry)\w*", "采矿/矿浆"),
    (r"\b(?:marine|ship|vessel|bunker|maritime)\w*", "船业/海事"),
    (r"\b(?:cosmetic|personal\s*care|beauty|skincare)\w*", "化妆品/个人护理"),
    (r"\b(?:automotive|car\s*|vehicle)\w*", "汽车"),
    (r"\b(?:lubricant|grease|engine\s*oil)\w*", "润滑油"),
    (r"\b(?:chemical|process\s*industry|reactor)\w*", "化工"),
]

# ── 技术特征词 ─────────────────────────────────────────────────────────────────

FEATURE_PATTERNS = [
    (r"\bArrhenius\b", "阿伦尼乌斯方程"),
    (r"\b(?:shear\s*rate|shear\s*stress)\w*", "剪切力/剪切速率"),
    (r"\b(?:non[\s-]*Newtonian|nonNewtonian)\w*", "非牛顿流体"),
    (r"\bNewtonian\b", "牛顿流体"),
    (r"\b(?:shear\s*thinning|pseudoplastic)\w*", "剪切变稀/假塑性"),
    (r"\b(?:shear\s*thickening|dilatant)\w*", "剪切变稠/胀流性"),
    (r"\b(?:intrinsic\s*viscosity|inherent\s*viscosity)\w*", "特性粘度"),
    (r"\b(?:dynamic\s*viscosity|absolute\s*viscosity)\w*", "动态粘度"),
    (r"\b(?:kinematic\s*viscosity)\w*", "运动粘度"),
    (r"\b(?:capillary\s*rheology|capillary\s*viscomet)\w*", "毛细管流变学"),
    (r"\b(?:density|specific\s*gravity)\w*", "密度"),
    (r"\b(?:thixotrop|rheopex)\w*", "触变性/震凝性"),
    (r"\b(?:viscoelastic|elastic\s*modulus)\w*", "粘弹性"),
    (r"\b(?:yield\s*stress|Bingham)\w*", "屈服应力"),
    (r"\b(?:temperature\s*compensat)\w*", "温度补偿"),
    (r"\b(?:inline|in-line|on[\s-]*line|process)\s*(?:viscosity|viscometer)\w*", "在线粘度测量"),
    (r"\b(?:reproducib|repeatab)\w*", "重复性"),
    (r"\b(?:4[\s-]*20\s*mA|Modbus|HART|PROFIBUS|PROFINET|EtherNet)\w*", "工业通讯协议"),
    (r"\b(?:resonator|vibrating|tuning\s*fork|oscillat)\w*", "振动式传感器"),
    (r"\b(?:rotational|torque|spindle)\w*", "旋转式测量"),
]


def load_seo_data():
    """Load competitor_seo.json"""
    path = os.path.join(DATA_DIR, "competitor_seo.json")
    if not os.path.exists(path):
        print(f"ERROR: {path} not found. Run 01_competitor_seo.py first.")
        sys.exit(1)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def build_gap_matrix(seo_data: dict) -> list:
    """
    Cross-reference all viscometer keywords across domains.
    Returns list of gap entries.
    """
    # Collect all unique visco keywords with rankings per domain
    all_kw = {}  # {keyword: {sv, cpc, rankings: {domain: rank}}}
    
    for domain, data in seo_data.items():
        if "error" in data:
            continue
        for kw in data.get("visco_keywords", []):
            k = kw["keyword"]
            sv = kw.get("search_volume") or kw.get("sv") or 0
            rank = kw.get("rank_absolute") or kw.get("rank")
            url = kw.get("url", "")
            
            if k not in all_kw:
                all_kw[k] = {
                    "keyword": k,
                    "search_volume": sv,
                    "cpc": kw.get("cpc", 0),
                    "rankings": {},
                    "urls": {},
                }
            
            all_kw[k]["rankings"][domain] = rank
            all_kw[k]["urls"][domain] = url
            # Use max SV across domains
            all_kw[k]["search_volume"] = max(all_kw[k]["search_volume"], sv)

    # Build gap list
    domains_present = [
        d for d, data in seo_data.items()
        if "error" not in data and data.get("visco_keywords")
    ]
    
    gaps = []
    for k, v in all_kw.items():
        entry = {
            "keyword": k,
            "search_volume": v["search_volume"],
            "cpc": v["cpc"],
            "domains_ranking": len(v["rankings"]),
            "rankings": {},
        }
        
        for domain in domains_present:
            rank = v["rankings"].get(domain)
            entry["rankings"][domain] = rank if rank else None
        
        # Determine gap status for intellistone
        intel_rank = entry["rankings"].get("intellistone-sci.com")
        if intel_rank is None:
            entry["gap_status"] = "critical"  # 未排名
        elif intel_rank > 30:
            entry["gap_status"] = "weak"  # 排名靠后
        elif intel_rank <= 10:
            entry["gap_status"] = "strong"  # 已覆盖
        else:
            entry["gap_status"] = "moderate"  # 中等
        
        # Compute "opportunity score": SV × number of competitors ranking
        entry["opportunity_score"] = v["search_volume"] * len(v["rankings"])
        
        # Only include keywords with SV > 0 and at least 1 ranking
        if entry["search_volume"] > 0 and len(v["rankings"]) > 0:
            gaps.append(entry)

    gaps.sort(key=lambda x: -x["opportunity_score"])
    return gaps


def analyze_content_keywords(seo_data: dict) -> dict:
    """
    Classify keywords by industry and feature type.
    """
    industry_counts = Counter()
    feature_counts = Counter()
    industry_feature_cooc = defaultdict(lambda: Counter())

    for domain, data in seo_data.items():
        if "error" in data:
            continue
        for kw in data.get("visco_keywords", []):
            text = kw["keyword"].lower()
            
            # Detect industries
            kw_industries = set()
            for pat, label in INDUSTRY_PATTERNS:
                if re.search(pat, text):
                    industry_counts[label] += 1
                    kw_industries.add(label)
            
            # Detect features
            for pat, label in FEATURE_PATTERNS:
                if re.search(pat, text):
                    feature_counts[label] += 1
                    for ind in kw_industries:
                        industry_feature_cooc[ind][label] += 1

    return {
        "industry_counts": dict(industry_counts.most_common()),
        "feature_counts": dict(feature_counts.most_common()),
        "cooccurrence": {
            ind: dict(feats.most_common(15))
            for ind, feats in industry_feature_cooc.items()
        }
    }


def build_domain_comparison(seo_data: dict) -> list:
    """Build a clean comparison table of all domains."""
    rows = []
    for domain, data in sorted(
        seo_data.items(),
        key=lambda x: -(x[1].get("metrics", {}).get("etv", 0))
    ):
        m = data.get("metrics", {})
        if not m:
            rows.append({
                "domain": domain,
                "brand": data.get("brand", domain),
                "total_kw": 0, "etv": 0,
                "pos1": 0, "pos2_3": 0, "pos4_10": 0,
                "visco_kw": 0, "error": data.get("error", ""),
            })
            continue
        
        visco = data.get("visco_keywords", [])
        rows.append({
            "domain": domain,
            "brand": data.get("brand", domain),
            "total_kw": m["total_keywords"],
            "etv": m["etv"],
            "pos1": m["pos_1"],
            "pos2_3": m["pos_2_3"],
            "pos4_10": m["pos_4_10"],
            "top10": m["pos_1"] + m["pos_2_3"] + m["pos_4_10"],
            "is_new": m.get("is_new", 0),
            "visco_kw": len(visco),
            "top_visco_kw": sorted(visco, key=lambda x: -(x.get("search_volume") or x.get("sv") or 0))[:5],
        })
    return rows


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print("Loading competitor SEO data...")
    seo_data = load_seo_data()
    print(f"  {len(seo_data)} domains loaded\n")

    # 1. Domain comparison
    print("Building domain comparison...")
    comparison = build_domain_comparison(seo_data)

    # 2. Gap analysis
    print("Running keyword gap analysis...")
    gaps = build_gap_matrix(seo_data)
    
    critical = sum(1 for g in gaps if g["gap_status"] == "critical")
    weak = sum(1 for g in gaps if g["gap_status"] == "weak")
    strong = sum(1 for g in gaps if g["gap_status"] == "strong")
    print(f"  {len(gaps)} keywords analyzed")
    print(f"  🔴 Critical (not ranking): {critical}")
    print(f"  🟡 Weak (rank >30): {weak}")
    print(f"  🟢 Strong (rank ≤10): {strong}")

    # Show top gap opportunities
    print("\n  Top 10 opportunities:")
    for g in gaps[:10]:
        status = {"critical": "🔴", "weak": "🟡", "strong": "🟢", "moderate": "🟠"}[g["gap_status"]]
        competitors = [d for d, r in g["rankings"].items() if r]
        print(f"    {status} {g['keyword'][:50]} (SV={g['search_volume']:,}) "
              f"— ranked by {', '.join(competitors[:4])}")

    # 3. Content keyword analysis
    print("\nRunning content keyword classification...")
    content = analyze_content_keywords(seo_data)
    print(f"  {len(content['industry_counts'])} industries, "
          f"{len(content['feature_counts'])} feature terms")

    # 4. Save
    output = {
        "domain_comparison": comparison,
        "keyword_gaps": gaps,
        "content_analysis": content,
        "summary": {
            "total_domains": len(seo_data),
            "total_keywords_analyzed": len(gaps),
            "critical_gaps": critical,
            "weak_gaps": weak,
            "strong_positions": strong,
        }
    }

    output_path = os.path.join(DATA_DIR, "keyword_gap.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    
    print(f"\nSaved: {output_path}")


if __name__ == "__main__":
    main()
