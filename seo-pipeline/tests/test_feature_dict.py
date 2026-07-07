import importlib.util, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import feature_dict as fd

def test_seed_dict_bilingual():
    assert fd.METRICS["dynamic viscosity"] == "动态粘度"
    assert fd.PRINCIPLES["non-newtonian"] == "非牛顿流体"

def test_all_terms_merges_metrics_and_principles():
    terms = fd.all_terms()
    assert ("shear rate", "剪切速率") in terms.items()
    assert ("arrhenius equation", "阿伦尼乌斯方程") in terms.items()

def test_merge_discovered_dedupes_and_keeps_seed_translation():
    discovered = {"dynamic viscosity": "WRONG", "thixotropy": "触变性"}
    merged = fd.merge_discovered(discovered)
    assert merged["dynamic viscosity"] == "动态粘度"   # 种子优先
    assert merged["thixotropy"] == "触变性"            # 新词补入
