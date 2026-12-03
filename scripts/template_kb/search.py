# -*- coding: utf-8 -*-
"""Stage3b · 模板骨架检索 CLI（混合召回 + 结构化过滤）。

用法:
  python scripts/template_kb/search.py --query "时序动量排名"
  python scripts/template_kb/search.py --operator ts_mean --category time_series --limit 10
  python scripts/template_kb/search.py --query "中性化" --legacy no --json
"""
from __future__ import annotations

import argparse
import json
import sys

try:
    from . import retriever
except ImportError:  # pragma: no cover
    import retriever


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--query", default="", help="语义/FTS 查询（可空，仅按结构化条件筛）")
    ap.add_argument("--operator", help="精确匹配算子，如 ts_mean")
    ap.add_argument("--category", help="结构族: cross_sectional/time_series/composite/group_relative/unary_transform/other")
    ap.add_argument("--heat", help="热度: consensus/shared/single_source")
    ap.add_argument("--source-side", dest="source_side", help="来源侧: ADMIN_ORIGINAL/TOP100_2026Q4/FORUM_NEW/MIXED")
    ap.add_argument("--legacy", choices=["yes", "no"], help="yes=旧目录重合, no=新骨架")
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--json", action="store_true", dest="as_json")
    a = ap.parse_args(argv)

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    rows = retriever.search(
        query=a.query.strip(),
        operator=a.operator,
        category=a.category,
        heat=a.heat,
        source_side=a.source_side,
        legacy=a.legacy,
        top_k=a.limit,
    )
    if a.as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        print(retriever.format_rows(rows, a.query))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
