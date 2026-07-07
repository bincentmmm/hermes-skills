import json, os, sys
from docx import Document
import config

def _add_kv_table(doc, headers: list, rows: list):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Light Grid Accent 1"
    for i, h in enumerate(headers):
        table.rows[0].cells[i].text = h
    for row in rows:
        cells = table.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = str(val)
    return table

def _section_products(doc, products: list):
    doc.add_heading("一、竞品型号与技术参数总览", level=1)
    rows = []
    for p in products:
        specs = "; ".join(f"{k}: {v}" for k, v in (p.get("specs") or {}).items())
        rows.append([p.get("model", "—"), specs or "—", p.get("principle_type", "—")])
    if rows:
        _add_kv_table(doc, ["型号 Model", "核心参数 Specs", "工作原理 Principle"], rows)
    else:
        doc.add_paragraph("（无产品数据）")

def _section_industries(doc, industries: list):
    doc.add_heading("二、主流应用行业与标杆项目剖析", level=1)
    for rec in industries:
        doc.add_heading(", ".join(rec.get("industries", [])) or "（未分类行业）", level=2)
        doc.add_paragraph("标杆客户: " + (", ".join(rec.get("benchmark_clients", [])) or "—"))
        doc.add_paragraph("落地案例: " + (", ".join(rec.get("projects", [])) or "—"))

def _section_features(doc, feature_words: list, cooccur: dict):
    doc.add_heading("三、核心技术原理与高频术语库", level=1)
    rows = [[w["en"], w["zh"], w["count"]] for w in feature_words]
    if rows:
        _add_kv_table(doc, ["术语 EN", "中文", "频次"], rows)
    doc.add_heading("高频共现词组", level=2)
    for c in cooccur.get("industry_x_principle", [])[:15]:
        doc.add_paragraph(f"{c['industry']} ↔ {c['principle']} (×{c['count']})", style="List Bullet")

def build_brand_doc(brand: str, matrix: dict, entities: dict) -> "Document":
    doc = Document()
    doc.add_heading(f"竞品资料库 · {brand}", level=0)
    products = [p for p in entities.get("products", []) if p.get("brand") == brand]
    industries = [r for r in entities.get("industries", []) if r.get("brand") == brand]
    fw = [w for w in matrix.get("feature_words", []) if brand in w.get("brands", [])]
    _section_products(doc, products)
    _section_industries(doc, industries)
    _section_features(doc, fw, matrix.get("cooccurrence", {}))
    return doc

def build_industry_doc(industry: str, matrix: dict, entities: dict) -> "Document":
    doc = Document()
    doc.add_heading(f"行业资料库 · {industry}", level=0)
    products = entities.get("products", [])
    industries = [r for r in entities.get("industries", []) if industry in r.get("industries", [])]
    _section_products(doc, products)
    _section_industries(doc, industries)
    _section_features(doc, matrix.get("feature_words", []), matrix.get("cooccurrence", {}))
    return doc

def main():
    mpath = os.path.join(config.DATA_DIR, "competitor_matrix.json")
    epath = os.path.join(config.DATA_DIR, "entities.json")
    if not (os.path.exists(mpath) and os.path.exists(epath)):
        print("ERROR: Run 03b_analyze.py first.")
        sys.exit(1)
    with open(mpath, encoding="utf-8") as f:
        matrix = json.load(f)
    with open(epath, encoding="utf-8") as f:
        entities = json.load(f)

    by_brand = os.path.join("reports", "by_brand")
    by_industry = os.path.join("reports", "by_industry")
    os.makedirs(by_brand, exist_ok=True)
    os.makedirs(by_industry, exist_ok=True)

    def _safe(name): return "".join(c if c.isalnum() or c in " -_" else "_" for c in name).strip()

    for brand in sorted(matrix.get("brands", {})):
        if not brand:
            continue
        doc = build_brand_doc(brand, matrix, entities)
        doc.save(os.path.join(by_brand, f"{_safe(brand)}.docx"))

    all_inds = sorted({i for r in entities.get("industries", []) for i in r.get("industries", [])})
    for ind in all_inds:
        doc = build_industry_doc(ind, matrix, entities)
        doc.save(os.path.join(by_industry, f"{_safe(ind)}.docx"))

    print(f"Reports → {by_brand}/ ({len(matrix.get('brands', {}))} brands), "
          f"{by_industry}/ ({len(all_inds)} industries)")

if __name__ == "__main__":
    main()
