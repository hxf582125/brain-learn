# -*- coding: utf-8 -*-
"""Stage 3a · 模板目录结构化查询（无向量检索）。

读 catalog.jsonl，按算子/分组槽/来源/字段类型/标记/骨架哈希过滤；支持导出 JSONL。
纯本地只读，不回测、不提交。

示例:
  python scripts/template_kb/query.py --operator ts_mean --group-slot
  python scripts/template_kb/query.py --source-side ADMIN_ORIGINAL --limit 20
  python scripts/template_kb/query.py --skeleton tpl.829bd31f8bf03c42
  python scripts/template_kb/query.py --flag domain_sensitive --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    from .kb import TEMPLATE_KB_DIR
except ImportError:  # pragma: no cover
    from kb import TEMPLATE_KB_DIR

VALID_FLAGS = {"market_constant", "domain_sensitive", "window_overflow", "blocklist_match"}
# 本轮实际产出的来源侧；WANGGE_SKILL / INTERNAL 为方案预留枚举，暂无来源产出
VALID_SIDES = {"ADMIN_ORIGINAL", "TOP100_2026Q4", "FORUM_NEW", "REFERENCE_OTHER", "MIXED"}


def load_catalog(path: Path, include_quarantine: bool) -> list[dict]:
    rows: list[dict] = []
    if path.exists():
        rows += [json.loads(l) for l in path.open(encoding="utf-8") if l.strip()]
    if include_quarantine:
        q = path.with_name("catalog_quarantine.jsonl")
        if q.exists():
            rows += [json.loads(l) for l in q.open(encoding="utf-8") if l.strip()]
    return rows


def matches(tpl: dict, args: argparse.Namespace) -> bool:
    if args.operator:
        ops = set(tpl["operator_list"])
        if not all(op in ops for op in args.operator):
            return False
    if args.group_slot and "GROUP" not in tpl["skeleton"]:
        return False
    if args.no_group and "GROUP" in tpl["skeleton"]:
        return False
    if args.source_side and tpl["source_side"] not in args.source_side:
        return False
    if args.field_type and tpl["field_type"] != args.field_type:
        return False
    if args.status and tpl["status"] != args.status:
        return False
    if args.flag:
        for flag in args.flag:
            if not tpl["flags"].get(flag):
                return False
    if args.skeleton:
        key = args.skeleton.lower()
        if key not in tpl["template_id"].lower() and key not in tpl["skeleton_sha256"]:
            return False
    if args.keyword:
        blob = (tpl["skeleton"] + " " + " ".join(tpl["raw_expression"])).lower()
        if not all(k.lower() in blob for k in args.keyword):
            return False
    return True


def format_row(tpl: dict) -> str:
    flags = [k for k, v in tpl["flags"].items() if v]
    ops = ",".join(tpl["operator_list"])
    return (f"{tpl['template_id']}  [{tpl['field_type']}/{tpl['source_side']}/"
            f"origins={len(tpl['origins'])}]  ops={ops}\n    {tpl['skeleton']}"
            + (f"\n    flags={','.join(flags)}" if flags else ""))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--catalog", default=str(TEMPLATE_KB_DIR / "catalog.jsonl"))
    ap.add_argument("--include-quarantine", action="store_true")
    ap.add_argument("--operator", nargs="+", help="必须同时包含的算子（可多个）")
    ap.add_argument("--group-slot", action="store_true", help="骨架含分组槽 GROUP")
    ap.add_argument("--no-group", action="store_true", help="骨架不含分组槽")
    ap.add_argument("--source-side", nargs="+", choices=sorted(VALID_SIDES))
    ap.add_argument("--field-type", choices=["MATRIX", "VECTOR"])
    ap.add_argument("--status", default=None, help="条目状态过滤；不传则不限状态")
    ap.add_argument("--flag", nargs="+", choices=sorted(VALID_FLAGS))
    ap.add_argument("--skeleton", help="template_id 片段或骨架哈希前缀")
    ap.add_argument("--keyword", nargs="+", help="骨架/原始表达式包含的关键词")
    ap.add_argument("--limit", type=int, default=50)
    ap.add_argument("--json", action="store_true", help="输出 JSONL")
    a = ap.parse_args(argv)

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    catalog = load_catalog(Path(a.catalog), a.include_quarantine)
    hits = [t for t in catalog if matches(t, a)]
    hits.sort(key=lambda t: (-len(t["origins"]), t["template_id"]))

    if a.json:
        for tpl in hits[: a.limit]:
            print(json.dumps(tpl, ensure_ascii=False))
    else:
        for tpl in hits[: a.limit]:
            print(format_row(tpl))
        print(f"\n[total] {len(hits)} 条命中（显示 {min(a.limit, len(hits))}）", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
