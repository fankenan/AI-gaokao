#!/usr/bin/env python3
"""构建 staging 目录：将知识库 Markdown 文件按 collection 分类复制"""
import json
import shutil
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
REPO_ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else PROJECT_DIR.parent / "高考仓库"
STAGING_ROOT = PROJECT_DIR / "data" / "staging"
MANIFEST_PATH = STAGING_ROOT / "manifest.json"

# 别名学校页（排除）
ALIAS_PAGES = {"中国地质大学(北京).md", "中国矿业大学(北京).md", "中国石油大学(北京).md"}


def walk_md(directory: Path) -> list[Path]:
    if not directory.exists():
        return []
    return sorted([fp for fp in directory.rglob("*.md") if fp.is_file()])


def main():
    if not REPO_ROOT.exists():
        print(f"[ERROR] 知识库根目录不存在: {REPO_ROOT}")
        sys.exit(1)

    plan = [
        ("policies_rules", [REPO_ROOT / "01_政策规则"]),
        ("province_data", [REPO_ROOT / "02_省份数据"]),
        ("schools", [REPO_ROOT / "03_院校库"]),
        ("majors", [REPO_ROOT / "04_专业库"]),
        ("style_cases", [REPO_ROOT / "05_张雪峰风格库", REPO_ROOT / "06_案例库"]),
        ("score_rules", [REPO_ROOT / "07_录取数据"]),
    ]

    summary = {}

    for key, dirs in plan:
        target = STAGING_ROOT / key
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True, exist_ok=True)

        files = []
        for d in dirs:
            for fp in walk_md(d):
                if key == "schools" and fp.name in ALIAS_PAGES:
                    continue
                if key == "score_rules":
                    # 只复制规则说明文件，不复制数据文件
                    if fp.suffix not in (".md",):
                        continue
                rel = fp.relative_to(REPO_ROOT)
                dest = target / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(fp, dest)
                files.append(str(rel))

        summary[key] = {"count": len(files), "targetDir": str(target)}
        print(f"  {key}: {len(files)} 个文件")

    STAGING_ROOT.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[OK] Staging 构建完成，manifest: {MANIFEST_PATH}")


if __name__ == "__main__":
    main()
