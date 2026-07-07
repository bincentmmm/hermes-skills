import importlib.util, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def load_crawl():
    spec = importlib.util.spec_from_file_location(
        "crawl", os.path.join(os.path.dirname(__file__), "..", "01_crawl.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def test_brand_for_url_maps_domain():
    c = load_crawl()
    assert c.brand_for_url("https://rheonics.com/products/srv/") == "Rheonics"
    assert c.brand_for_url("https://www.marimex-america.com/x") == "Marimex"

def test_brand_for_url_unknown_returns_domain():
    c = load_crawl()
    assert c.brand_for_url("https://unknown-vendor.io/p") == "unknown-vendor.io"

def test_classify_page_type():
    c = load_crawl()
    assert c.classify_page_type("https://x.com/products/abc") == "product"
    assert c.classify_page_type("https://x.com/blog/post-1") == "content"
    assert c.classify_page_type("https://x.com/industries/food") == "industry"
    assert c.classify_page_type("https://x.com/about") == "other"
