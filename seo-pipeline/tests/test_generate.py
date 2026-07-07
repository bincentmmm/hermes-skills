import importlib.util, os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def load_generate():
    spec = importlib.util.spec_from_file_location(
        "generate", os.path.join(os.path.dirname(__file__), "..", "04_generate.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

from unittest.mock import MagicMock

FAKE_BLOG = json.dumps({
    "title": "How Inline Viscometers Improve Process Control",
    "meta_description": "Discover how inline viscometers deliver real-time viscosity data to optimize industrial processes.",
    "keywords_used": ["inline viscometer", "process control"],
    "body": "## Introduction\nInline viscometers are essential...\n\n## Benefits\nReal-time data...",
})

def test_generate_blog_returns_correct_keys():
    gen = load_generate()
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value.choices[0].message.content = FAKE_BLOG
    result = gen.generate_blog(mock_client, "Process Control", ["inline viscometer", "process control"])
    assert "title" in result
    assert "meta_description" in result
    assert "body" in result
    assert "keywords_used" in result
    assert result["category"] == "Process Control"

def test_generate_blog_attaches_category():
    gen = load_generate()
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value.choices[0].message.content = FAKE_BLOG
    result = gen.generate_blog(mock_client, "Industrial Apps", ["viscosity"])
    assert result["category"] == "Industrial Apps"
