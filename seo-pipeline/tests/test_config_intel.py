import importlib.util, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import config

def test_competitor_urls_merged_and_deduped():
    urls = config.COMPETITOR_URLS
    assert any("brookfieldengineering.com" in u for u in urls)
    assert any("cambridgeviscosity.com" in u for u in urls)
    assert any("anton-paar.com" in u for u in urls)   # 旧的保留
    assert len(urls) == len(set(urls))                # 去重

def test_brand_map_has_known_domains():
    assert config.BRAND_MAP["rheonics.com"] == "Rheonics"
    assert config.BRAND_MAP["marimex.de"] == "Marimex"

def test_page_type_paths_defined():
    assert "/products" in config.PAGE_TYPE_PATHS["product"]
    assert "/blog" in config.PAGE_TYPE_PATHS["content"]
    assert "/industries" in config.PAGE_TYPE_PATHS["industry"]
