import importlib.util, json, os, sys
from unittest.mock import MagicMock
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def load_analyze():
    spec = importlib.util.spec_from_file_location(
        "analyze", os.path.join(os.path.dirname(__file__), "..", "03b_analyze.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def test_scan_feature_words_counts_and_brands():
    a = load_analyze()
    terms = {"dynamic viscosity": "动态粘度", "shear rate": "剪切速率"}
    articles = [
        {"brand": "Rheonics", "content": "Dynamic viscosity and shear rate matter. Dynamic viscosity again."},
        {"brand": "Marimex", "content": "We measure shear rate inline."},
    ]
    result = a.scan_feature_words(articles, terms)
    dv = next(r for r in result if r["en"] == "dynamic viscosity")
    assert dv["count"] == 2
    assert dv["zh"] == "动态粘度"
    assert set(dv["brands"]) == {"Rheonics"}
    sr = next(r for r in result if r["en"] == "shear rate")
    assert set(sr["brands"]) == {"Rheonics", "Marimex"}

def test_scan_feature_words_sorted_desc_and_drops_zero():
    a = load_analyze()
    terms = {"density": "密度", "thixotropy": "触变性"}
    articles = [{"brand": "X", "content": "density density density"}]
    result = a.scan_feature_words(articles, terms)
    assert result[0]["en"] == "density"      # 频次降序
    assert all(r["en"] != "thixotropy" for r in result)   # 0 频次丢弃

def test_cooccur_model_param_same_window():
    a = load_analyze()
    products = [{"brand": "Hydramotion", "model": "XL7",
                 "specs": {}, "url": "u",
                 "content": "The XL7 reports dynamic viscosity directly."}]
    params = {"dynamic viscosity": "动态粘度"}
    rows = a.cooccur_model_param(products, params, window=200)
    assert {"model": "XL7", "param": "dynamic viscosity", "count": 1} in rows

def test_cooccur_industry_principle_same_page():
    a = load_analyze()
    industries = [{"industries": ["petrochemical"],
                   "content": "In petrochemical use the Arrhenius equation applies."}]
    principles = {"arrhenius equation": "阿伦尼乌斯方程"}
    rows = a.cooccur_industry_principle(industries, principles)
    assert {"industry": "petrochemical", "principle": "arrhenius equation", "count": 1} in rows

def test_discover_feature_words_parses_and_lowercases():
    a = load_analyze()
    client = MagicMock()
    client.chat.completions.create.return_value.choices[0].message.content = json.dumps(
        {"terms": [{"en": "Herschel-Bulkley model", "zh": "赫歇尔-巴尔克莱模型"},
                   {"en": "Thixotropy", "zh": "触变性"}]})
    out = a.discover_feature_words(client, ["some corpus text"])
    assert out["herschel-bulkley model"] == "赫歇尔-巴尔克莱模型"
    assert out["thixotropy"] == "触变性"
