#!/usr/bin/env python3
"""
SEO 竞品情报管线 — 主控脚本
用法:
  python run_seo_intel.py               # 运行全部（跳过已有缓存）
  python run_seo_intel.py --force       # 强制重跑全部
  python run_seo_intel.py --skip-dfs    # 跳过 DataForSEO（仅用已有数据）
  python run_seo_intel.py --report-only # 仅生成报告
"""

import argparse
import os
import subprocess
import sys
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

STAGES = [
    ("01_competitor_seo.py", "competitor_seo.json", "竞品 SEO 域名分析 (DataForSEO)"),
    ("02_keyword_gap.py", "keyword_gap.json", "关键词缺口分析"),
    ("03_export_report.py", None, "Excel 综合报告"),
]


def run_stage(script: str, output: str, description: str, force: bool, skip_dfs: bool) -> bool:
    script_path = os.path.join(BASE_DIR, script)
    
    if not os.path.exists(script_path):
        print(f"  ✗ Script not found: {script_path}")
        return False
    
    # Check cache
    if output:
        output_path = os.path.join(BASE_DIR, "data", output)
        if os.path.exists(output_path) and not force:
            print(f"  ↷ {script}: 跳过 ({output} 已存在)")
            return True

    # Skip DataForSEO if requested
    if skip_dfs and "competitor_seo" in script:
        print(f"  ↷ {script}: 跳过 (--skip-dfs)")
        return True

    print(f"  ▶ {script}: {description}")
    start = time.time()
    
    result = subprocess.run(
        [sys.executable, script_path],
        cwd=BASE_DIR,
        capture_output=False,
        text=True,
    )
    
    elapsed = time.time() - start
    if result.returncode != 0:
        print(f"  ✗ {script} 失败 (exit {result.returncode}, {elapsed:.1f}s)")
        return False
    
    print(f"  ✓ {script} 完成 ({elapsed:.1f}s)")
    return True


def main():
    parser = argparse.ArgumentParser(description="SEO 竞品情报管线")
    parser.add_argument("--force", action="store_true", help="强制重跑全部 stage")
    parser.add_argument("--skip-dfs", action="store_true", help="跳过 DataForSEO API 调用")
    parser.add_argument("--report-only", action="store_true", help="仅生成 Excel 报告")
    args = parser.parse_args()

    os.chdir(BASE_DIR)
    
    print("=" * 55)
    print("  SEO Competitive Intelligence Pipeline")
    print("=" * 55)
    print()

    for script, output, description in STAGES:
        if args.report_only and "export" not in script:
            print(f"  ↷ {script}: 跳过 (--report-only)")
            continue
        
        ok = run_stage(script, output, description, args.force, args.skip_dfs)
        if not ok:
            print(f"\n✗ Pipeline 在 {script} 中断")
            sys.exit(1)
        print()

    print("=" * 55)
    print("  ✅ Pipeline 完成")
    print(f"  报告: reports/SEO_Competitive_Intelligence.xlsx")
    print("=" * 55)


if __name__ == "__main__":
    main()
