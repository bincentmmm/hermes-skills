import importlib.util, os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def load_crawl():
    spec = importlib.util.spec_from_file_location(
        "crawl", os.path.join(os.path.dirname(__file__), "..", "01_crawl.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

import pytest
from unittest.mock import MagicMock

def _make_map_result(links):
    """Mock V1MapResponse."""
    result = MagicMock()
    result.links = links
    return result

def _make_scrape_page(title, markdown):
    """Mock V1FirecrawlDocument returned by scrape_url.
    title lives in metadata dict (top-level title is None in v4 SDK)."""
    page = MagicMock()
    page.title = None
    page.markdown = markdown
    page.metadata = {"title": title}
    return page

def test_is_viscometer_related_matches_keyword():
    crawl = load_crawl()
    assert crawl.is_viscometer_related("Inline Viscometer for Oil", "https://example.com/blog") is True

def test_is_viscometer_related_ignores_unrelated():
    crawl = load_crawl()
    assert crawl.is_viscometer_related("Density Meter Overview", "https://example.com/density") is False

def test_is_viscometer_related_matches_url():
    crawl = load_crawl()
    assert crawl.is_viscometer_related("Product Page", "https://example.com/viscosity-sensor") is True

def test_crawl_site_filters_and_returns_articles():
    crawl = load_crawl()
    mock_app = MagicMock()
    # map_url returns one viscometer URL and one unrelated URL
    mock_app.map_url.return_value = _make_map_result([
        "https://ex.com/viscometer-guide",
        "https://ex.com/density-meter",
    ])
    # scrape_url is only called for the viscometer URL
    mock_app.scrape_url.return_value = _make_scrape_page("Viscometer Guide", "A" * 600)
    results = crawl.crawl_site(mock_app, "https://ex.com")
    assert len(results) == 1
    assert results[0]["title"] == "Viscometer Guide"
    assert results[0]["url"] == "https://ex.com/viscometer-guide"

def test_crawl_site_skips_short_content():
    crawl = load_crawl()
    mock_app = MagicMock()
    mock_app.map_url.return_value = _make_map_result([
        "https://ex.com/viscometry-basics",
    ])
    mock_app.scrape_url.return_value = _make_scrape_page("Viscometry Basics", "short")
    results = crawl.crawl_site(mock_app, "https://ex.com")
    assert len(results) == 0

def test_crawl_site_handles_scrape_error_gracefully():
    crawl = load_crawl()
    mock_app = MagicMock()
    mock_app.map_url.return_value = _make_map_result([
        "https://ex.com/inline-viscometer",
    ])
    mock_app.scrape_url.side_effect = Exception("timeout")
    results = crawl.crawl_site(mock_app, "https://ex.com")
    assert len(results) == 0  # error logged, pipeline continues
