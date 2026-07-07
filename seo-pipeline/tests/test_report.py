import importlib.util, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def load_report():
    spec = importlib.util.spec_from_file_location(
        "report", os.path.join(os.path.dirname(__file__), "..", "06_report.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

SAMPLE_MATRIX = {
    "brands": {"Rheonics": {"models": ["SRV"], "industries": ["food"], "clients": ["ClientX"]}},
    "feature_words": [{"en": "dynamic viscosity", "zh": "动态粘度", "count": 5, "brands": ["Rheonics"]}],
    "cooccurrence": {
        "model_x_param": [{"model": "SRV", "param": "dynamic viscosity", "count": 3}],
        "industry_x_principle": [{"industry": "food", "principle": "non-newtonian", "count": 2}],
        "industry_x_model_x_case": [{"industry": "food", "model": "Rheonics", "case": "dairy line", "count": 1}],
    },
}
SAMPLE_ENTITIES = {
    "products": [{"brand": "Rheonics", "model": "SRV", "specs": {"viscosity": "0.5-50000 cP"},
                  "principle_type": "torsional resonance"}],
    "industries": [{"brand": "Rheonics", "industries": ["food"],
                    "benchmark_clients": ["ClientX"], "projects": ["dairy line"]}],
    "content": [],
}

def test_build_brand_doc_has_three_sections(tmp_path):
    r = load_report()
    doc = r.build_brand_doc("Rheonics", SAMPLE_MATRIX, SAMPLE_ENTITIES)
    headings = [p.text for p in doc.paragraphs if p.style.name.startswith("Heading")]
    assert any("型号与技术参数" in h for h in headings)
    assert any("应用行业与标杆" in h for h in headings)
    assert any("技术原理与高频术语" in h for h in headings)

def test_build_industry_doc_runs(tmp_path):
    r = load_report()
    doc = r.build_industry_doc("food", SAMPLE_MATRIX, SAMPLE_ENTITIES)
    assert len(doc.paragraphs) > 0
    assert len(doc.tables) >= 1
