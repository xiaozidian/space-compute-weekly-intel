#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path


SOURCE_MAP_NAMES = {
    "source_map.csv",
    "source_map.xlsx",
}

EVENT_DB_NAMES = {
    "event_database.csv",
    "event_database.xlsx",
}

FINANCING_KEYWORDS = [
    "企查查",
    "融资",
    "工商",
    "股东",
    "qcc",
    "financing",
    "funding",
    "shareholder",
]

REPORT_KEYWORDS = [
    "周报",
    "weekly",
    "report",
    "简报",
]

REFERENCE_DOC_NAMES = {
    "weekly-system-workflow.md",
    "reporting-playbook.md",
    "output-template.md",
    "source_map_rules.md",
    "event_database_template.csv",
    "manual_financing_import_template.csv",
}

DATA_EXTS = {".csv", ".xlsx", ".xls", ".tsv"}
REPORT_EXTS = {".md", ".docx", ".pdf"}


class ChineseArgumentParser(argparse.ArgumentParser):
    def format_help(self) -> str:
        return super().format_help().replace("usage:", "用法：")


def list_files(root: Path) -> list[Path]:
    return [p for p in root.rglob("*") if p.is_file()]


def rel(paths: list[Path], root: Path) -> list[str]:
    return sorted(str(p.relative_to(root)) for p in paths)


def match_names(files: list[Path], names: set[str]) -> list[Path]:
    lowered = {n.lower() for n in names}
    return [p for p in files if p.name.lower() in lowered]


def match_keywords(files: list[Path], keywords: list[str], exts: set[str]) -> list[Path]:
    matches = []
    for p in files:
        if p.name in REFERENCE_DOC_NAMES:
            continue
        if p.suffix.lower() not in exts:
            continue
        name = p.name.lower()
        if any(k.lower() in name for k in keywords):
            matches.append(p)
    return matches


def main() -> int:
    parser = ChineseArgumentParser(
        description="检查太空算力周报本周工作文件夹中的必要输入。",
        add_help=False,
        usage="check_inputs.py [-h] [--allow-missing-financing] [--require-history] 本周文件夹",
    )
    positional = parser.add_argument_group("位置参数")
    optional = parser.add_argument_group("可选参数")
    positional.add_argument("folder", metavar="本周文件夹", help="需要检查的本周工作文件夹。")
    optional.add_argument("-h", "--help", action="help", help="显示帮助信息并退出。")
    optional.add_argument("--allow-missing-financing", action="store_true", help="允许缺少企查查/融资/工商变更导入文件，仅用于公开信息草稿。")
    optional.add_argument("--require-financing", action="store_true", help=argparse.SUPPRESS)
    optional.add_argument("--require-history", action="store_true", help="将事件库或过往周报视为必要输入。")
    args = parser.parse_args()

    root = Path(args.folder).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        print(json.dumps({"ok": False, "error": f"未找到文件夹：{root}"}, ensure_ascii=False, indent=2))
        return 2

    files = list_files(root)
    source_maps = match_names(files, SOURCE_MAP_NAMES)
    event_db = match_names(files, EVENT_DB_NAMES)
    financing = match_keywords(files, FINANCING_KEYWORDS, DATA_EXTS)
    prior_reports = match_keywords(files, REPORT_KEYWORDS, REPORT_EXTS)

    required_missing = []
    optional_missing = []

    if not source_maps:
        required_missing.append("缺少信息源地图：请提供 source_map.csv 或 source_map.xlsx")
    if not args.allow_missing_financing and not financing:
        required_missing.append("缺少企查查/融资/工商变更导出文件（.csv/.xlsx/.tsv）")
    elif not financing:
        optional_missing.append("未发现手工融资导出文件；当前只允许生成公开信息草稿，不可生成完整周报")
    if args.require_history and not event_db and not prior_reports:
        required_missing.append("缺少历史输入：请提供 event_database.csv/.xlsx 或过往周报")
    elif not event_db:
        optional_missing.append("未发现 event_database.csv/.xlsx；如需历史去重或事件沉淀，请补充")

    result = {
        "ok": not required_missing,
        "folder": str(root),
        "found": {
            "source_map": rel(source_maps, root),
            "manual_financing_import": rel(financing, root),
            "event_database": rel(event_db, root),
            "prior_reports": rel(prior_reports, root),
        },
        "required_missing": required_missing,
        "optional_missing": optional_missing,
        "next_prompt": "",
    }

    if required_missing:
        result["next_prompt"] = "请先补齐 required_missing 中列出的文件。缺少企查查/融资/工商变更导出时，不生成完整融资模块；若本轮只做公开信息草稿，请重新运行并加 --allow-missing-financing。"
    elif optional_missing:
        result["next_prompt"] = "可以继续公开信息草稿；如需完整周报或历史去重，请补齐 optional_missing 中列出的文件。"
    else:
        result["next_prompt"] = "输入文件齐备，可以进入阶段 1：生成本周扫描计划。"

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not required_missing else 1


if __name__ == "__main__":
    raise SystemExit(main())
