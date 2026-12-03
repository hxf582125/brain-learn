# -*- coding: utf-8 -*-
"""Stage 1 · 片段抽取 + 静态校验。

读 Stage0 manifest.jsonl，逐篇原文抽取片段，过 strict_unary 静态闸：
  - 通过 -> fragments_candidate.jsonl（payload + 溯源）
  - 拒绝 -> rejected.jsonl（原因 + 溯源）
纯本地、无回测、无提交；原文只读。

用法:
  python scripts/template_kb/extract.py
  python scripts/template_kb/extract.py --buckets reference,posts
  python scripts/template_kb/extract.py --limit 200
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

try:
    from .audit import build_allowed_operators, strict_unary
    from .fragments import extract_fragments
    from .kb import TEMPLATE_KB_DIR, WS
except ImportError:  # pragma: no cover
    from audit import build_allowed_operators, strict_unary
    from fragments import extract_fragments
    from kb import TEMPLATE_KB_DIR, WS


def load_manifest(manifest_path: Path, buckets: list[str] | None, limit: int | None) -> list[dict]:
    rows: list[dict] = []
    with manifest_path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if buckets and row["bucket"] not in buckets:
                continue
            rows.append(row)
            if limit and len(rows) >= limit:
                break
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--buckets", default="")
    ap.add_argument("--limit", type=int, default=None, help="仅处理前 N 篇（调试）")
    ap.add_argument("--manifest", default=str(TEMPLATE_KB_DIR / "manifest.jsonl"))
    ap.add_argument("--out-dir", default=str(TEMPLATE_KB_DIR))
    a = ap.parse_args(argv)

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    buckets = [b.strip() for b in a.buckets.split(",") if b.strip()] or None
    out_dir = Path(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest_path = Path(a.manifest)
    if not manifest_path.exists():
        print(f"[error] manifest 不存在: {manifest_path}；先跑 manifest.py", flush=True)
        return 2
    rows = load_manifest(manifest_path, buckets, a.limit)
    print(f"[plan] 待处理篇目={len(rows)} 白名单算子={len(build_allowed_operators())}", flush=True)

    candidates: list[dict] = []
    rejected: list[dict] = []
    reason_counter: Counter[str] = Counter()
    bucket_candidate: Counter[str] = Counter()
    t0 = time.time()

    for i, row in enumerate(rows, 1):
        text = (WS / row["rel_path"]).read_text(encoding="utf-8-sig", errors="replace")
        for frag in extract_fragments(text):
            base = {
                "post_id": row["post_id"],
                "bucket": row["bucket"],
                "rel_path": row["rel_path"],
                "source_sha256": row["sha256"],
                "line": frag["line"],
                "extraction_format": frag["format"],
                "local_names": frag["local_names"],
                "raw_expression": frag["raw_expression"],
            }
            payload, reason = strict_unary(frag)
            if payload is not None:
                candidates.append({**base, **payload})
                bucket_candidate[row["bucket"]] += 1
            else:
                rejected.append({**base, "reason": reason})
                reason_counter[reason.split(":")[0]] += 1
        if i % 500 == 0:
            print(f"[progress] {i}/{len(rows)} candidates={len(candidates)} rejected={len(rejected)}", flush=True)

    cand_path = out_dir / "fragments_candidate.jsonl"
    with cand_path.open("w", encoding="utf-8", newline="\n") as f:
        for c in candidates:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    rej_path = out_dir / "rejected.jsonl"
    with rej_path.open("w", encoding="utf-8", newline="\n") as f:
        for r in rejected:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    summary = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "posts_scanned": len(rows),
        "fragments": len(candidates) + len(rejected),
        "candidates": len(candidates),
        "rejected": len(rejected),
        "candidates_by_bucket": dict(bucket_candidate),
        "rejection_reasons": dict(reason_counter.most_common()),
    }
    (out_dir / "extract_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[done] fragments={summary['fragments']} candidates={len(candidates)} rejected={len(rejected)}", flush=True)
    print(f"[out] {cand_path}", flush=True)
    print(f"[out] {rej_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
