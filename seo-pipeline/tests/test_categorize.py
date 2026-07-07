import importlib.util, os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def load_categorize():
    spec = importlib.util.spec_from_file_location(
        "categorize", os.path.join(os.path.dirname(__file__), "..", "03_categorize.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

from unittest.mock import MagicMock

FAKE_CATEGORIES_RESPONSE = json.dumps({
    "Viscosity Measurement Principles": ["viscosity measurement", "inline viscometer"],
    "Industrial Applications": ["process control", "oil viscosity"],
})

def test_categorize_keywords_parses_response():
    cat = load_categorize()
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value.choices[0].message.content = FAKE_CATEGORIES_RESPONSE
    result = cat.categorize_keywords(mock_client, ["viscosity measurement", "inline viscometer"])
    assert "Viscosity Measurement Principles" in result
    assert "inline viscometer" in result["Viscosity Measurement Principles"]

def test_categorize_keywords_returns_dict():
    cat = load_categorize()
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value.choices[0].message.content = FAKE_CATEGORIES_RESPONSE
    result = cat.categorize_keywords(mock_client, ["any keyword"])
    assert isinstance(result, dict)
    for v in result.values():
        assert isinstance(v, list)
