# -*- coding: utf-8 -*-
"""Stage 2 · 骨架归一去重 + 黑名单打标 + 跨来源对照。

读 Stage1 fragments_candidate.jsonl，按 skeleton_sha256 归并多来源 origins，
产出结构化模板目录 catalog.jsonl 与去重对照 dedupe_report.json。
不回测、不提交；状态默认 UNTESTED / 证据 U。

用法:
  python scripts/template_kb/catalog.py
  python scripts/template_kb/catalog.py --candidate <jsonl> --out-dir <dir>
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

try:
    from .audit import canonical_skeleton, skeleton_hash
    from .kb import TEMPLATE_KB_DIR, WS
except ImportError:  # pragma: no cover
    from audit import canonical_skeleton, skeleton_hash
    from kb import TEMPLATE_KB_DIR, WS

LEGACY_CATALOG = WS / "legacy_core" / "Core" / "factor" / "templates" / "forum_catalog"
TEMPLATES_50_50 = WS / "wq_research_v2" / "config" / "templates_50_50.json"
BLOCKLIST = WS / "wq_research_v2" / "config" / "buggy_templates_blocklist.json"

# 50_50 占位符统一归一
SLOT_RE = re.compile(r"\{(?:x|field|base|data|input)\}|<[^>]+>", re.I)


def infer_source_side(bucket: str, rel_path: str) -> str:
    if bucket == "reference":
        if "admin_posts" in rel_path:
            return "ADMIN_ORIGINAL"
        if "top100" in rel_path:
            return "TOP100_2026Q4"
        # 其余参考帖不兜底算 admin，单列待归类来源侧
        return "REFERENCE_OTHER"
    return "FORUM_NEW"


def origin_from_candidate(c: dict) -> dict:
    return {
        "post_id": c["post_id"],
        "bucket": c["bucket"],
        "source_url": None,
        "source_relation": None,
        "source_section": None,
        "source_author": None,
        "source_path": c["rel_path"],
        "source_line": c["line"],
        "source_sha256": c["source_sha256"],
        "expression_sha256": __import__("hashlib").sha256(
            c["raw_expression"].encode("utf-8")).hexdigest(),
        "extraction_format": c["extraction_format"],
    }


def load_legacy_skeleton_hashes() -> set[str]:
    hashes: set[str] = set()
    if not LEGACY_CATALOG.exists():
        return hashes
    for tj in LEGACY_CATALOG.rglob("templates.json"):
        try:
            data = json.loads(tj.read_text(encoding="utf-8-sig"))
        except (ValueError, OSError):
            continue
        entries = data if isinstance(data, list) else data.get("templates", [])
        for e in entries:
            if isinstance(e, dict) and e.get("skeleton_sha256"):
                hashes.add(e["skeleton_sha256"])
    return hashes


def normalize_5050_expr(expr: str) -> str:
    expr = SLOT_RE.sub("{field}", expr)
    return canonical_skeleton(expr)


def load_5050_skeleton_hashes() -> set[str]:
    hashes: set[str] = set()
    if not TEMPLATES_50_50.exists():
        return hashes
    data = json.loads(TEMPLATES_50_50.read_text(encoding="utf-8-sig"))

    def collect(node):
        if isinstance(node, dict):
            for key in ("expr_matrix", "expr_vector", "pc_signed_power", "sub_universe_nested",
                        "tail_ranked", "tvr_hump", "tvr_target"):
                val = node.get(key)
                if isinstance(val, str):
                    hashes.add(skeleton_hash(normalize_5050_expr(val)))
            for v in node.values():
                collect(v)
        elif isinstance(node, list):
            for v in node:
                collect(v)

    collect(data)
    return hashes


def load_blocklist_config() -> dict:
    if not BLOCKLIST.exists():
        return {}
    return json.loads(BLOCKLIST.read_text(encoding="utf-8-sig"))


def load_blocked_skeletons(cfg: dict) -> set[str]:
    blocked: set[str] = set()
    for expr in cfg.get("blocked_normalized_expressions", []):
        expr = SLOT_RE.sub("{field}", expr)
        blocked.add(skeleton_hash(canonical_skeleton(expr)))
    return blocked


_WINDOW_RE = {
    "ts_backfill": re.compile(r"ts_backfill\([^,]+,\s*(\d+)"),
    "ts_product": re.compile(r"ts_product\([^,]+,\s*(\d+)"),
}


def classify_flags(tpl: dict, cfg: dict, blocked: set[str]) -> list[str]:
    """返回隔离原因列表；空列表表示可入主目录。同时回填 flags。"""
    reasons: list[str] = []
    flags = tpl["flags"]
    ops = set(tpl["operator_list"])
    raw_blob = " ".join(tpl["raw_expression"]).lower()

    if tpl["skeleton_sha256"] in blocked:
        reasons.append("BLOCKED_NORMALIZED_EXPRESSION")
        flags["blocklist_match"] = True

    market_const_ops = set(cfg.get("market_constant_calls", []))
    domain_ops = set(cfg.get("domain_sensitive_ops", []))
    if ops & market_const_ops and re.search(r",\s*market\)", raw_blob):
        flags["market_constant"] = True
    else:
        flags["market_constant"] = False
    flags["domain_sensitive"] = bool(ops & domain_ops)

    max_backfill = int(cfg.get("max_ts_backfill_window", 504))
    max_product = int(cfg.get("max_ts_product_window", 60))
    window_overflow = False
    for expr in tpl["raw_expression"]:
        m = _WINDOW_RE["ts_backfill"].search(expr)
        if m and int(m.group(1)) > max_backfill:
            window_overflow = True
        m = _WINDOW_RE["ts_product"].search(expr)
        if m and int(m.group(1)) > max_product:
            window_overflow = True
    flags["window_overflow"] = window_overflow
    return reasons


def _lead_member(members: list[dict]) -> dict:
    """代表实例选择规则：行情基础族优先，其次表达式更短，保持可复现。"""
    def rank(c: dict) -> tuple:
        family = c.get("field_family")
        return (0 if family == "base" else 1, len(c.get("formula", "")), c["raw_expression"])
    return sorted(members, key=rank)[0]


def aggregate(rows: list[dict]) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for c in rows:
        groups.setdefault(c["skeleton_sha256"], []).append(c)

    catalog: list[dict] = []
    for sha, members in groups.items():
        lead = _lead_member(members)
        origins = [origin_from_candidate(c) for c in members]
        raw_values = sorted({c["raw_expression"] for c in members})
        operator_list = sorted({op for c in members for op in c["calls"]})
        skeleton = lead["canonical_formula_skeleton"]
        group_slots = skeleton.count("GROUP")
        numeric_slots = skeleton.count("N")
        vector = any(op.startswith("vec_") for op in operator_list)
        source_sides = sorted({infer_source_side(c["bucket"], c["rel_path"]) for c in members})
        families = {c.get("field_family") for c in members if c.get("field_family")}
        single_dataset = len(families) <= 1

        catalog.append({
            "template_id": "tpl." + sha[:16],
            "skeleton": skeleton,
            "skeleton_sha256": sha,
            "formula_matrix": lead["formula"],
            "formula_vector": None,
            "raw_expression": raw_values,
            "slots": {
                "field_count": 1,
                "group_slots": group_slots,
                "numeric_slots": numeric_slots,
                "abstract_fields": ["audit_field"],
            },
            "operator_list": operator_list,
            "op_count": lead["total_operator_count"],
            "function_count": lead["function_count"],
            "nesting_depth": lead.get("nesting_depth", skeleton.count("(")),
            "field_families": sorted(families),
            "category": None,
            "template_class": None,
            "stages": [],
            "field_type": "VECTOR" if vector else "MATRIX",
            "source_side": source_sides[0] if len(source_sides) == 1 else "MIXED",
            "origins": origins,
            "status": "UNTESTED",
            "crowded": None,
            "evidence_tag": "U",
            "coordinates": None,
            "economic_idea": None,
            "flags": {
                "decision3_compliant": True,
                "single_dataset": single_dataset,
                "blocklist_match": False,
                "forbidden_operator": False,
            },
            "note": None,
        })
    return catalog


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--candidate", default=str(TEMPLATE_KB_DIR / "fragments_candidate.jsonl"))
    ap.add_argument("--out-dir", default=str(TEMPLATE_KB_DIR))
    a = ap.parse_args(argv)

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out_dir = Path(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    with Path(a.candidate).open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))

    legacy_hashes = load_legacy_skeleton_hashes()
    hashes_5050 = load_5050_skeleton_hashes()
    cfg = load_blocklist_config()
    blocked = load_blocked_skeletons(cfg)

    catalog = aggregate(rows)
    clean: list[dict] = []
    quarantined: list[dict] = []
    in_legacy = in_5050 = blocked_hit = cross_family_n = 0
    market_n = domain_n = window_n = 0
    for tpl in catalog:
        sha = tpl["skeleton_sha256"]
        if sha in legacy_hashes:
            in_legacy += 1
        if sha in hashes_5050:
            in_5050 += 1
        reasons = classify_flags(tpl, cfg, blocked)
        if not tpl["flags"]["single_dataset"]:
            reasons.append("CROSS_FIELD_FAMILY")
            cross_family_n += 1
        if reasons:
            blocked_hit += 1
            tpl["quarantine_reasons"] = reasons
            quarantined.append(tpl)
            continue
        clean.append(tpl)
        if tpl["flags"]["market_constant"]:
            market_n += 1
        if tpl["flags"]["domain_sensitive"]:
            domain_n += 1
        if tpl["flags"]["window_overflow"]:
            window_n += 1

    clean.sort(key=lambda t: (-len(t["origins"]), t["template_id"]))
    cat_path = out_dir / "catalog.jsonl"
    with cat_path.open("w", encoding="utf-8", newline="\n") as f:
        for tpl in clean:
            f.write(json.dumps(tpl, ensure_ascii=False) + "\n")

    q_path = out_dir / "catalog_quarantine.jsonl"
    with q_path.open("w", encoding="utf-8", newline="\n") as f:
        for tpl in quarantined:
            f.write(json.dumps(tpl, ensure_ascii=False) + "\n")

    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "candidate_fragments": len(rows),
        "unique_skeletons": len(catalog),
        "clean_skeletons": len(clean),
        "quarantined_skeletons": len(quarantined),
        "multi_origin_skeletons": sum(1 for t in clean if len(t["origins"]) > 1),
        "overlap_legacy_catalog": in_legacy,
        "overlap_templates_50_50": in_5050,
        "blocklist_matches": blocked_hit,
        "cross_field_family_quarantined": cross_family_n,
        "clean_market_constant_flag": market_n,
        "clean_domain_sensitive_flag": domain_n,
        "clean_window_overflow_flag": window_n,
        "legacy_skeleton_hashes_loaded": len(legacy_hashes),
        "templates_50_50_skeleton_hashes_loaded": len(hashes_5050),
        "blocked_skeletons_loaded": len(blocked),
    }
    (out_dir / "dedupe_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[done] fragments={len(rows)} unique={len(catalog)} clean={len(clean)} "
          f"quarantined={len(quarantined)} legacy_overlap={in_legacy} 5050_overlap={in_5050}", flush=True)
    print(f"[out] {cat_path}", flush=True)
    print(f"[out] {q_path}", flush=True)
    print(f"[out] {out_dir / 'dedupe_report.json'}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
