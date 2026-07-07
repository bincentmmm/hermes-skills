import importlib.util, os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def load_extract():
    spec = importlib.util.spec_from_file_location(
        "extract", os.path.join(os.path.dirname(__file__), "..", "02_extract.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

import pytest
from unittest.mock import MagicMock

FAKE_ARTICLE = {"url": "https://ex.com/visc", "site": "https://ex.com",
                "title": "Viscometer 101", "content": "X" * 500}

FAKE_DEEPSEEK_RESPONSE = json.dumps({
    "summary": "A great article about viscometers.",
    "keywords": [
        {"keyword": "inline viscometer", "intent": "commercial"},
        {"keyword": "viscosity measurement", "intent": "informational"},
    ]
})

def test_extract_keywords_parses_response():
    extract = load_extract()
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value.choices[0].message.content = FAKE_DEEPSEEK_RESPONSE
    result = extract.extract_keywords(mock_client, FAKE_ARTICLE)
    assert result["summary"] == "A great article about viscometers."
    assert len(result["keywords"]) == 2
    assert result["keywords"][0]["keyword"] == "inline viscometer"

def test_save_excel_creates_file(tmp_path):
    extract = load_extract()
    results = [
        {"title": "Art1", "site": "https://ex.com",
         "keywords": [{"keyword": "viscosity", "intent": "informational"}]},
    ]
    xlsx_path = str(tmp_path / "out.xlsx")
    extract.save_excel(results, xlsx_path)
    assert os.path.exists(xlsx_path)

def test_save_excel_has_correct_columns(tmp_path):
    import openpyxl
    extract = load_extract()
    results = [
        {"title": "Art1", "site": "https://ex.com",
         "keywords": [{"keyword": "viscosity", "intent": "informational"}]},
    ]
    xlsx_path = str(tmp_path / "out.xlsx")
    extract.save_excel(results, xlsx_path)
    wb = openpyxl.load_workbook(xlsx_path)
    ws = wb.active
    headers = [ws.cell(1, c).value for c in range(1, 5)]
    assert headers == ["Article Title", "Source Site", "Keyword", "Search Intent"]
