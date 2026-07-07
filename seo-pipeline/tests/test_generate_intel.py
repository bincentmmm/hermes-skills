import importlib.util, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def load_generate():
    spec = importlib.util.spec_from_file_location(
        "generate", os.path.join(os.path.dirname(__file__), "..", "04_generate.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def test_build_competitor_intel_summarizes_matrix():
    g = load_generate()
    matrix = {
        "feature_words": [{"en": "dynamic viscosity", "zh": "动态粘度", "count": 9, "brands": ["Rheonics"]}],
        "cooccurrence": {"industry_x_principle": [{"industry": "food", "principle": "non-newtonian", "count": 4}]},
        "brands": {},
    }
    text = g.build_competitor_intel(matrix)
    assert "dynamic viscosity" in text
    assert "food" in text
    assert "competitor intelligence" in text.lower()

def test_build_competitor_intel_empty_returns_empty_string():
    g = load_generate()
    assert g.build_competitor_intel({}) == ""
