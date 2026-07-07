#!/usr/bin/env python3
"""
Stage 3 — 综合 Excel 报告生成
读取 competitor_seo.json + keyword_gap.json，生成精良的 Excel 报告。
输出: reports/SEO_Competitive_Intelligence.xlsx
"""

import json
import os
import sys
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side, numbers
from openpyxl.utils import get_column_letter

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
REPORT_DIR = os.path.join(BASE_DIR, "reports")
os.makedirs(REPORT_DIR, exist_ok=True)

# ── Styles ─────────────────────────────────────────────────────────────────────
HFONT   = Font(name="Arial", size=10, bold=True, color="FFFFFF")
HFILL   = PatternFill(start_color="2F5496", end_color="2F5496", fill_type="solid")
HFILL2  = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
DFONT   = Font(name="Arial", size=10)
BFONT   = Font(name="Arial", size=10, bold=True)
REDFONT = Font(name="Arial", size=10, bold=True, color="9C0006")
TITLEF  = Font(name="Arial", size=14, bold=True, color="1F3864")
SUBTITLE = Font(name="Arial", size=10, color="666666", italic=True)

GFILL = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
YFILL = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
RFILL = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
BFILL = PatternFill(start_color="BDD7EE", end_color="BDD7EE", fill_type="solid")

BORDER = Border(
    left=Side("thin", "D9E2F3"), right=Side("thin", "D9E2F3"),
    top=Side("thin", "D9E2F3"), bottom=Side("thin", "D9E2F3"),
)
CA = Alignment(horizontal="center", vertical="center", wrap_text=True)
LA = Alignment(horizontal="left", vertical="center", wrap_text=True)

def sh(ws, row, cols, fill=None):
    """Style header row."""
    for c in range(1, cols + 1):
        cell = ws.cell(row=row, column=c)
        cell.font = HFONT
        cell.fill = fill or HFILL
        cell.alignment = CA
        cell.border = BORDER

def sd(ws, row, col, bold=False, alignment=None):
    """Style data cell."""
    cell = ws.cell(row=row, column=col)
    cell.font = BFONT if bold else DFONT
    cell.border = BORDER
    cell.alignment = alignment or CA

def rating_label(etv):
    if etv > 10000: return "★★★★★ 霸主"
    if etv > 5000:  return "★★★★ 强劲"
    if etv > 1000:  return "★★★★ 强劲"
    if etv > 100:   return "★★★ 中等"
    if etv > 10:    return "★★ 小型"
    return "★ 待起步"


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    # Load data
    seo_path = os.path.join(DATA_DIR, "competitor_seo.json")
    gap_path = os.path.join(DATA_DIR, "keyword_gap.json")

    if not os.path.exists(seo_path):
        print("ERROR: competitor_seo.json not found. Run 01_competitor_seo.py first.")
        sys.exit(1)

    with open(seo_path, encoding="utf-8") as f:
        seo = json.load(f)

    gaps = None
    if os.path.exists(gap_path):
        with open(gap_path, encoding="utf-8") as f:
            gaps = json.load(f)

    wb = Workbook()

    # ═══════════════════════════════════════════════════════════════════════════
    # Sheet 1: 竞品实力总览
    # ═══════════════════════════════════════════════════════════════════════════
    ws1 = wb.active
    ws1.title = "竞品SEO实力"

    # Title row
    ws1.merge_cells("A1:L1")
    ws1.cell(row=1, column=1, value="在线粘度计 — 竞品 SEO 实力总览").font = TITLEF
    ws1.cell(row=1, column=1).alignment = Alignment(horizontal="left", vertical="center")
    ws1.row_dimensions[1].height = 28

    ws1.merge_cells("A2:L2")
    ws1.cell(row=2, column=1, value=f"数据来源: DataForSEO Labs · 更新: {datetime.now().strftime('%Y-%m-%d %H:%M')} · 目标市场: United States").font = SUBTITLE

    headers1 = [
        "域名", "品牌", "有机关键词", "ETV 流量价值", "#1 排名", "#2-3",
        "#4-10", "首页 Top10", "粘度相关 KW", "最佳排名关键词", "排名", "搜索量",
    ]
    hrow = 4
    for c, h in enumerate(headers1, 1):
        ws1.cell(row=hrow, column=c, value=h)
    sh(ws1, hrow, len(headers1))

    # Sort: ETV desc
    domains_sorted = sorted(
        seo.items(),
        key=lambda x: -(x[1].get("metrics", {}).get("etv", 0) if "error" not in x[1] else -1)
    )

    row = hrow + 1
    for domain, data in domains_sorted:
        m = data.get("metrics", {})
        brand = data.get("brand", domain)
        error = data.get("error", "")

        if error:
            vals = [domain, brand, "-", "-", "-", "-", "-", "-", "-", f"⚠️ {error}", "-", "-"]
        else:
            vk = data.get("visco_keywords", [])
            best = max(vk, key=lambda x: x["search_volume"]) if vk else None
            top10 = m["pos_1"] + m["pos_2_3"] + m["pos_4_10"] if m else 0
            vals = [
                domain, brand, m.get("total_keywords", 0), m.get("etv", 0),
                m.get("pos_1", 0), m.get("pos_2_3", 0), m.get("pos_4_10", 0),
                top10, len(vk),
                best["keyword"][:50] if best else "-",
                f"#{best['rank_absolute']}" if best else "-",
                best["search_volume"] if best else 0,
            ]

        for c, v in enumerate(vals, 1):
            ws1.cell(row=row, column=c, value=v)
            sd(ws1, row, c)

        # Formatting
        ws1.cell(row=row, column=1).alignment = LA
        ws1.cell(row=row, column=2).alignment = LA
        ws1.cell(row=row, column=10).alignment = LA
        if isinstance(vals[3], (int, float)) and vals[3] > 0:
            ws1.cell(row=row, column=4).number_format = "#,##0"
            if vals[3] > 5000:
                ws1.cell(row=row, column=4).fill = GFILL
        if isinstance(vals[2], (int, float)):
            ws1.cell(row=row, column=3).number_format = "#,##0"
        if isinstance(vals[11], (int, float)):
            ws1.cell(row=row, column=12).number_format = "#,##0"

        # Highlight IntelliStone
        if domain == "intellistone-sci.com":
            for c in range(1, len(headers1) + 1):
                ws1.cell(row=row, column=c).fill = YFILL

        # ETV rating in column
        if isinstance(vals[3], (int, float)):
            notes_col = len(headers1) + 1
            rating = rating_label(vals[3])
            ws1.cell(row=row, column=notes_col, value=rating)
            sd(ws1, row, notes_col, alignment=LA)
            if "霸主" in rating:
                ws1.cell(row=row, column=notes_col).fill = GFILL
                ws1.cell(row=row, column=notes_col).font = Font(name="Arial", size=10, bold=True, color="006100")

        row += 1

    # Add rating header
    ws1.cell(row=hrow, column=len(headers1) + 1, value="评级")
    sh(ws1, hrow, len(headers1) + 1)

    # Summary row
    row += 1
    ws1.merge_cells(start_row=row, start_column=1, end_row=row, end_column=len(headers1) + 1)
    ws1.cell(row=row, column=1,
             value="intellistone-sci.com (我们) — 12 个有机关键词, ETV=$2. 重点对标 Rheonics (755 kw, 23 粘度词) 和 Brookfield (1,424 kw, 32 粘度词)"
             ).font = Font(name="Arial", size=10, bold=True, color="C00000", italic=True)

    # Column widths
    widths1 = [28, 18, 12, 16, 8, 8, 10, 12, 12, 42, 8, 10, 18]
    for c, w in enumerate(widths1, 1):
        ws1.column_dimensions[get_column_letter(c)].width = w

    ws1.freeze_panes = f"A{hrow + 1}"

    # ═══════════════════════════════════════════════════════════════════════════
    # Sheet 2: 关键词缺口
    # ═══════════════════════════════════════════════════════════════════════════
    if gaps:
        ws2 = wb.create_sheet("关键词缺口")

        ws2.merge_cells("A1:M1")
        ws2.cell(row=1, column=1, value="关键词缺口分析 — IntelliStone 未覆盖的高价值关键词").font = TITLEF
        ws2.row_dimensions[1].height = 28

        domains_list = [d["domain"] for d in gaps.get("domain_comparison", []) if d.get("visco_kw", 0) > 0][:7]
        headers2 = ["状态", "关键词", "搜索量", "CPC", "机会分"] + \
                   [d.replace(".com", "")[:12] for d in domains_list]

        hrow2 = 3
        for c, h in enumerate(headers2, 1):
            ws2.cell(row=hrow2, column=c, value=h)
        sh(ws2, hrow2, len(headers2))

        gap_list = gaps.get("keyword_gaps", [])
        row = hrow2 + 1
        for g in gap_list[:80]:  # Top 80
            status_icon = {"critical": "🔴", "weak": "🟡", "moderate": "🟠", "strong": "🟢"}[g["gap_status"]]
            vals = [
                status_icon,
                g["keyword"],
                g["search_volume"],
                g["cpc"],
                g["opportunity_score"],
            ]
            for d in domains_list:
                rank = g["rankings"].get(d)
                vals.append(f"#{rank}" if rank else "-")

            for c, v in enumerate(vals, 1):
                ws2.cell(row=row, column=c, value=v)
                sd(ws2, row, c)

            ws2.cell(row=row, column=2).alignment = LA
            if g["search_volume"]:
                ws2.cell(row=row, column=3).number_format = "#,##0"
            if g["cpc"]:
                ws2.cell(row=row, column=4).number_format = "$#,##0.00"

            # Color by status
            if g["gap_status"] == "critical":
                ws2.cell(row=row, column=1).fill = RFILL
                ws2.cell(row=row, column=2).fill = RFILL
            elif g["gap_status"] == "weak":
                ws2.cell(row=row, column=1).fill = YFILL

            row += 1

        widths2 = [6, 38, 10, 10, 10] + [10] * len(domains_list)
        for c, w in enumerate(widths2, 1):
            ws2.column_dimensions[get_column_letter(c)].width = w

        ws2.freeze_panes = f"A{hrow2 + 1}"

        # Legend
        row += 2
        ws2.cell(row=row, column=1, value="🔴 未排名 — 内容机会").font = REDFONT
        ws2.cell(row=row + 1, column=1, value="🟡 排名靠后 (>30) — 需优化").font = Font(name="Arial", size=10, color="9C6500")
        ws2.cell(row=row + 2, column=1, value="🟢 已覆盖 (≤10)").font = Font(name="Arial", size=10, color="006100")

    # ═══════════════════════════════════════════════════════════════════════════
    # Sheet 3: 逐页面排名
    # ═══════════════════════════════════════════════════════════════════════════
    ws3 = wb.create_sheet("逐页面排名")

    ws3.merge_cells("A1:H1")
    ws3.cell(row=1, column=1, value="竞品关键页面 SEO 排名明细").font = TITLEF
    ws3.row_dimensions[1].height = 28

    headers3 = ["品牌", "排名 URL", "关键词", "搜索量", "排名位置", "CPC", "页面类型推测", "评级"]
    hrow3 = 3
    for c, h in enumerate(headers3, 1):
        ws3.cell(row=hrow3, column=c, value=h)
    sh(ws3, hrow3, len(headers3))

    row = hrow3 + 1
    for domain, data in domains_sorted:
        if "error" in data:
            continue
        brand = data.get("brand", domain)
        vk = data.get("visco_keywords", [])
        if not vk:
            continue

        # Group by URL
        from collections import defaultdict
        by_url = defaultdict(list)
        for kw in vk:
            url = kw.get("url", "")
            if url:
                by_url[url].append(kw)

        for url, kws in sorted(by_url.items(), key=lambda x: -len(x[1])):
            top_kw = max(kws, key=lambda x: x["search_volume"])
            
            # Page type guess
            path = url.lower()
            if "/blog" in path or "/news" in path:
                ptype = "Blog"
            elif "/product" in path:
                ptype = "产品页"
            elif any(x in path for x in ["/solution", "/application", "/industry"]):
                ptype = "解决方案"
            elif "/viscosity" in path:
                ptype = "技术百科"
            else:
                ptype = "通用页"

            if len(kws) >= 5:
                rating = "🔥 核心流量页"
                fill = GFILL
            elif len(kws) >= 2:
                rating = "⭐ 重要页面"
                fill = YFILL
            else:
                rating = "📌 长尾"
                fill = None

            vals = [brand, url[:80], top_kw["keyword"][:40],
                    top_kw["search_volume"], f"#{top_kw['rank_absolute']}",
                    top_kw["cpc"], ptype, rating]

            for c, v in enumerate(vals, 1):
                ws3.cell(row=row, column=c, value=v)
                sd(ws3, row, c)

            ws3.cell(row=row, column=2).alignment = LA
            ws3.cell(row=row, column=3).alignment = LA
            if top_kw["search_volume"]:
                ws3.cell(row=row, column=4).number_format = "#,##0"
            if top_kw["cpc"]:
                ws3.cell(row=row, column=6).number_format = "$#,##0.00"
            if fill:
                ws3.cell(row=row, column=8).fill = fill
                ws3.cell(row=row, column=8).alignment = LA

            row += 1

    widths3 = [18, 55, 36, 10, 10, 10, 14, 18]
    for c, w in enumerate(widths3, 1):
        ws3.column_dimensions[get_column_letter(c)].width = w
    ws3.freeze_panes = f"A{hrow3 + 1}"

    # ═══════════════════════════════════════════════════════════════════════════
    # Sheet 4: 内容策略建议
    # ═══════════════════════════════════════════════════════════════════════════
    ws4 = wb.create_sheet("Blog内容策略")

    ws4.merge_cells("A1:G1")
    ws4.cell(row=1, column=1, value="Blog 内容策略 — 基于关键词缺口与竞品对标").font = TITLEF
    ws4.row_dimensions[1].height = 28

    headers4 = ["优先级", "Blog 主题", "目标关键词", "预估搜索量", "对标竞品", "内容类型", "策略说明"]
    hrow4 = 3
    for c, h in enumerate(headers4, 1):
        ws4.cell(row=hrow4, column=c, value=h)
    sh(ws4, hrow4, len(headers4))

    strategies = [
        [1, "Inline Viscometer: Complete Guide 2026",
         "inline viscometer, in-line viscometer, process viscometer",
         "~140", "Rheonics, Brookfield", "Pillar Page",
         "终极指南，整合所有产品对比参数，建立权威参考页"],
        [2, "Viscosity Measurement in Food & Beverage Processing",
         "food viscosity measurement, inline viscometer food, dairy viscosity",
         "~50", "Sofraser, Rheonics", "行业案例",
         "结合 Rheonics 的 cheese coagulation 案例和 Sofraser 的 food 方案"],
        [3, "Newtonian vs Non-Newtonian Fluids: Impact on Measurement",
         "newtonian vs non-newtonian, shear rate viscosity, pseudoplastic",
         "~80", "Rheonics, Anton Paar", "技术科普",
         "融入阿伦尼乌斯方程、剪切力原理，Rheonics 排名第1的技术词"],
        [4, "Petrochemical Viscosity Monitoring: Best Practices",
         "petrochemical viscosity, refinery viscometer, API viscosity",
         "~40", "Hydramotion, Brookfield", "行业深度",
         "石化行业标杆案例，Hydramotion 和 Brookfield 强项领域"],
        [5, "Temperature Compensated Viscosity: Arrhenius Model",
         "temperature compensated viscosity, arrhenius viscosity",
         "~30", "Rheonics", "技术 Blog",
         "Rheonics 的 Arrhenius Model 页面排名 #1，直接对标"],
        [6, "Viscosity Sensor Technology Comparison 2026",
         "viscosity sensor, viscometer comparison, tuning fork viscometer",
         "~60", "All brands", "对比指南",
         "横向对比 XL7 vs SRV vs FAST vs VA100，填补信息差"],
        [7, "Coating & Paint Viscosity Control: Reduce Waste",
         "coating viscosity, paint viscometer, inline viscosity control",
         "~40", "Rheonics, Sofraser", "ROI 案例",
         "降本增效角度切入，结合真实应用数据"],
        [8, "Pharma Viscosity Testing: GMP Compliance Guide",
         "pharmaceutical viscosity, biotech viscometer, GMP viscosity",
         "~30", "Anton Paar, Sofraser", "合规指南",
         "制药行业 GMP 规范，Anton Paar 流量优势领域"],
        [9, "How to Choose an Inline Viscometer: Buyer's Guide",
         "inline viscometer selection, viscometer buying guide, process viscometer selection",
         "~50", "All brands", "购买指南",
         "商业意图关键词，高转化率，竞品均未系统覆盖"],
        [10, "Viscosity Glossary: 50 Terms Engineers Should Know",
         "viscosity glossary, viscosity terms, dynamic vs kinematic viscosity",
         "~70", "Cambridge Viscosity", "Linkable Asset",
         "可被广泛引用的术语表，获取反链的核心资产"],
    ]

    for r, row_data in enumerate(strategies, hrow4 + 1):
        for c, v in enumerate(row_data, 1):
            ws4.cell(row=row, column=c, value=v)
            sd(ws4, row, c)
        ws4.cell(row=row, column=2).alignment = LA
        ws4.cell(row=row, column=3).alignment = LA
        ws4.cell(row=row, column=7).alignment = LA
        # Priority coloring
        prio = row_data[0]
        if prio <= 2:
            ws4.cell(row=row, column=1).fill = GFILL
            ws4.cell(row=row, column=1).font = Font(name="Arial", size=12, bold=True, color="006100")
        elif prio <= 5:
            ws4.cell(row=row, column=1).fill = BFILL

    widths4 = [8, 40, 48, 12, 24, 16, 42]
    for c, w in enumerate(widths4, 1):
        ws4.column_dimensions[get_column_letter(c)].width = w
    ws4.freeze_panes = f"A{hrow4 + 1}"

    # ═══════════════════════════════════════════════════════════════════════════
    # Save
    # ═══════════════════════════════════════════════════════════════════════════
    output = os.path.join(REPORT_DIR, "SEO_Competitive_Intelligence.xlsx")
    wb.save(output)
    print(f"✓ Saved: {output}")
    print(f"  Sheets: {wb.sheetnames}")


if __name__ == "__main__":
    main()
