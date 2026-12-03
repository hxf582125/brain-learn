# -*- coding: utf-8 -*-
"""Stage3a · 结构分类与质量分层（纯结构判断，不回测、不判有效）。

对 catalog.jsonl 每条骨架打标：结构族 category、复杂度 template_class、
来源热度 heat、是否需复核 risk、是否与旧目录重合 legacy。产出：
  catalog_classified.jsonl  原字段 + 评估标签
  quality_summary.json      分层计数 + 共识榜 + 待复核清单

规则只依据算子结构/来源数/既有 flags；经济有效性留待回测证据回填。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

try:
    from .catalog import load_legacy_skeleton_hashes
    from .kb import TEMPLATE_KB_DIR
except ImportError:  # pragma: no cover
    from catalog import load_legacy_skeleton_hashes
    from kb import TEMPLATE_KB_DIR

CROSS_OPS = {
    "rank", "group_rank", "group_zscore", "group_neutralize", "group_percentage",
    "scale", "normalize", "abs", "winsorize",
}
GROUP_REL_OPS = {
    "group_mean", "group_sum", "group_max", "group_min", "group_std_dev", "group_count",
}
UNARY_OPS = {"abs", "log", "sqrt", "inverse", "sign", "hump", "tail", "densify", "reverse", "signed_power"}

# 退化嫌疑：顶层同构子式自减 / 自除（A-A 或 A/A），结果恒等；合法比值两侧不同不会命中。
# 按括号配平做顶层切分，支持嵌套调用（旧版正则 [^()]* 无法匹配一层以上嵌套）。
def _split_top_level(expr: str, sep: str) -> tuple[str, str] | None:
    depth = 0
    for i, ch in enumerate(expr):
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif depth == 0 and ch == sep:
            return expr[:i], expr[i + 1:]
    return None


def _norm_side(side: str) -> str:
    return re.sub(r"\s+", "", side).strip("()")


def _degenerate(skeleton: str) -> bool:
    for sep in ("-", "/"):
        parts = _split_top_level(skeleton, sep)
        if parts:
            left, right = (_norm_side(x) for x in parts)
            if left and left == right:
                return True
    return False


def families(ops: set[str]) -> list[str]:
    found: list[str] = []
    if ops & CROSS_OPS:
        found.append("cross_sectional")
    if any(o.startswith("ts_") for o in ops):
        found.append("time_series")
    if ops & GROUP_REL_OPS:
        found.append("group_relative")
    if ops & UNARY_OPS and not (ops & (CROSS_OPS | GROUP_REL_OPS)):
        found.append("unary_transform")
    return found


def classify(tpl: dict, legacy: set[str]) -> dict:
    ops = set(tpl["operator_list"])
    fam = families(ops)
    if len(fam) >= 2 or len(ops) >= 3:
        category = "composite"
    elif fam:
        category = fam[0]
    else:
        category = "other"

    if len(ops) == 1:
        complexity = "simple_unary"
    elif len(ops) == 2:
        complexity = "two_stage"
    else:
        complexity = "composite_nested"

    n = len(tpl["origins"])
    heat = "consensus" if n >= 10 else ("shared" if n >= 2 else "single_source")

    flags = tpl["flags"]
    risk = []
    if flags.get("domain_sensitive"):
        risk.append("domain_sensitive")
    if flags.get("market_constant"):
        risk.append("market_constant")
    if flags.get("window_overflow"):
        risk.append("window_overflow")
    degenerate = _degenerate(tpl["skeleton"])
    if degenerate:
        risk.append("degenerate_self_op")

    return {
        **tpl,
        "category": category,
        "families": fam,
        "template_class": complexity,
        "heat": heat,
        "risk_review": risk,
        "degenerate": degenerate,
        "legacy_overlap": tpl["skeleton_sha256"] in legacy,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--catalog", default=str(TEMPLATE_KB_DIR / "catalog.jsonl"))
    ap.add_argument("--out-dir", default=str(TEMPLATE_KB_DIR))
    a = ap.parse_args(argv)

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    rows = [json.loads(l) for l in Path(a.catalog).open(encoding="utf-8") if l.strip()]
    legacy = load_legacy_skeleton_hashes()
    classified = [classify(t, legacy) for t in rows]
    degenerate = [t for t in classified if t["degenerate"]]
    clean = [t for t in classified if not t["degenerate"]]

    out_dir = Path(a.out_dir)
    cls_path = out_dir / "catalog_classified.jsonl"
    with cls_path.open("w", encoding="utf-8", newline="\n") as f:
        for t in clean:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    degen_path = out_dir / "catalog_degenerate.jsonl"
    with degen_path.open("w", encoding="utf-8", newline="\n") as f:
        for t in degenerate:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")

    summary = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "total": len(clean),
        "degenerate_excluded": len(degenerate),
        "by_category": dict(Counter(t["category"] for t in clean)),
        "by_complexity": dict(Counter(t["template_class"] for t in clean)),
        "by_heat": dict(Counter(t["heat"] for t in clean)),
        "legacy_overlap": sum(t["legacy_overlap"] for t in clean),
        "new_skeletons": sum(not t["legacy_overlap"] for t in clean),
        "needs_review": sum(bool(t["risk_review"]) for t in clean),
        "consensus_top": [
            {"id": t["template_id"], "skeleton": t["skeleton"], "ops": t["operator_list"],
             "origins": len(t["origins"]), "category": t["category"]}
            for t in sorted(clean, key=lambda x: -len(x["origins"]))[:15]
        ],
        "needs_review_list": [
            {"id": t["template_id"], "skeleton": t["skeleton"], "risk": t["risk_review"],
             "origins": len(t["origins"])}
            for t in clean if t["risk_review"]
        ],
        "degenerate_list": [
            {"id": t["template_id"], "skeleton": t["skeleton"], "origins": len(t["origins"])}
            for t in degenerate
        ],
    }
    (out_dir / "quality_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[done] clean={len(clean)} degenerate={len(degenerate)} "
          f"categories={summary['by_category']} heat={summary['by_heat']} "
          f"legacy={summary['legacy_overlap']} new={summary['new_skeletons']} "
          f"review={summary['needs_review']}", flush=True)
    print(f"[out] {cls_path}", flush=True)
    print(f"[out] {degen_path}", flush=True)
    print(f"[out] {out_dir / 'quality_summary.json'}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
