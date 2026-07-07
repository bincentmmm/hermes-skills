"""双语特征词种子词典 + 合并工具。键为小写英文，值为中文译名。"""

METRICS = {
    "intrinsic viscosity": "特性粘度",
    "intrinsic viscosity number": "特性粘数",
    "dynamic viscosity": "动态粘度",
    "kinematic viscosity": "运动粘度",
    "shear rate": "剪切速率",
    "shear stress": "剪切力",
    "density": "密度",
    "viscosity index": "粘度指数",
}

PRINCIPLES = {
    "arrhenius equation": "阿伦尼乌斯方程",
    "newtonian fluid": "牛顿流体",
    "non-newtonian": "非牛顿流体",
    "shear thinning": "剪切变稀",
    "shear thickening": "剪切变稠",
    "pseudoplastic": "假塑性流体",
    "capillary rheology": "毛细管流变学",
    "thixotropy": "触变性",
}


def all_terms() -> dict:
    """合并 METRICS + PRINCIPLES（英文小写 → 中文）。"""
    return {**METRICS, **PRINCIPLES}


def merge_discovered(discovered: dict) -> dict:
    """合并 LLM 发现的新词；种子词典的中文译名优先，新词补入。"""
    merged = dict(discovered)
    merged.update(all_terms())   # 种子覆盖，确保译名权威
    return merged
