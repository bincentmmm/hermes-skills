import importlib.util, os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from unittest.mock import MagicMock

def load_entities():
    spec = importlib.util.spec_from_file_location(
        "entities", os.path.join(os.path.dirname(__file__), "..", "02b_entities.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def _mock_client(payload: dict):
    client = MagicMock()
    client.chat.completions.create.return_value.choices[0].message.content = json.dumps(payload)
    return client

def test_extract_product_entity():
    e = load_entities()
    article = {"url": "u", "brand": "Rheonics", "page_type": "product",
               "title": "SRV", "content": "The SRV measures dynamic viscosity..."}
    client = _mock_client({"model": "SRV", "specs": {"viscosity": "0.5-50000 cP"},
                           "principle_type": "torsional resonance"})
    rec = e.extract_entity(client, article)
    assert rec["page_type"] == "product"
    assert rec["brand"] == "Rheonics"
    assert rec["model"] == "SRV"
    assert rec["url"] == "u"

def test_extract_industry_entity():
    e = load_entities()
    article = {"url": "u2", "brand": "Marimex", "page_type": "industry",
               "title": "Food", "content": "Used in food and dairy by ClientX..."}
    client = _mock_client({"industries": ["food"], "benchmark_clients": ["ClientX"],
                           "projects": ["dairy line monitoring"]})
    rec = e.extract_entity(client, article)
    assert rec["industries"] == ["food"]
    assert rec["benchmark_clients"] == ["ClientX"]

def test_extract_other_page_type_returns_none():
    e = load_entities()
    article = {"url": "u3", "brand": "X", "page_type": "other",
               "title": "About", "content": "..."}
    assert e.extract_entity(MagicMock(), article) is None

def test_group_entities_splits_by_type():
    e = load_entities()
    records = [
        {"page_type": "product", "model": "A"},
        {"page_type": "industry", "industries": ["food"]},
        {"page_type": "content", "title": "T"},
        {"page_type": "product", "model": "B"},
    ]
    grouped = e.group_entities(records)
    assert len(grouped["products"]) == 2
    assert len(grouped["industries"]) == 1
    assert len(grouped["content"]) == 1
