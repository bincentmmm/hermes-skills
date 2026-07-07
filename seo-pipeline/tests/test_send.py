import importlib.util, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def load_send():
    spec = importlib.util.spec_from_file_location(
        "send", os.path.join(os.path.dirname(__file__), "..", "05_send.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

FAKE_BLOGS = [
    {
        "title": "Viscometer Selection Guide",
        "category": "Product Selection",
        "meta_description": "How to choose the right viscometer.",
        "keywords_used": ["viscometer", "viscosity"],
        "body": "## Introduction\nChoosing a viscometer requires...",
    }
]

def test_build_html_contains_title():
    send = load_send()
    html = send.build_html(FAKE_BLOGS)
    assert "Viscometer Selection Guide" in html

def test_build_html_contains_keywords():
    send = load_send()
    html = send.build_html(FAKE_BLOGS)
    assert "viscometer" in html.lower()

def test_build_html_contains_meta():
    send = load_send()
    html = send.build_html(FAKE_BLOGS)
    assert "How to choose the right viscometer." in html

def test_build_html_is_valid_html():
    send = load_send()
    html = send.build_html(FAKE_BLOGS)
    assert html.startswith("<html>")
    assert html.endswith("</html>")
