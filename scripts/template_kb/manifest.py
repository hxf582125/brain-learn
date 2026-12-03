# -*- coding: utf-8 -*-
"""Stage 0 · 语料指纹盘点（只读）。

遍历三个语料桶，为每篇 Markdown 落一行指纹：post_id / 路径 / sha256 / 篇幅 /
是否含围栏代码块 / 宽口径算子调用命中。不抽取表达式、不建向量库、不写回原文。

用法:
  python scripts/template_kb/manifest.py                 # 全量三桶
  python scripts/template_kb/manifest.py --buckets posts
  python scripts/template_kb/manifest.py --out-dir <dir>

产出:
  <out-dir>/manifest.jsonl        每篇一行指纹
  <out-dir>/manifest_summary.json 分桶覆盖对账
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

try:
    from .kb import BUCKETS, CALLS_RE, FENCE_RE, POST_ID_RE, TEMPLATE_KB_DIR
except ImportError:  # pragma: no cover - 直接脚本运行
    from kb import BUCKETS, CALLS_RE, FENCE_RE, POST_ID_RE, TEMPLATE_KB_DIR


def post_id_from_path(p: Path) -> str | None:
    m = POST_ID_RE.search(p.name)
    return m.group(1) if m else None


def iter_md(bucket: str, root: Path):
    if not root.exists():
        return
    # reference/forum 递归；posts/articles 平铺
    iterator = root.rglob("*.md") if bucket == "reference" else root.glob("*.md")
    for path in sorted(iterator):
        if path.is_file():
            yield path


def fingerprint(path: Path, bucket: str, ws: Path) -> dict:
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig", errors="replace")
    calls = sorted(set(CALLS_RE.findall(text)))
    return {
        "post_id": post_id_from_path(path),
        "bucket": bucket,
        "rel_path": path.relative_to(ws).as_posix(),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "chars": len(text),
        "line_count": text.count("\n") + (0 if text.endswith("\n") else 1),
        "has_fence": bool(FENCE_RE.search(text)),
        "operator_hits": calls,
    }


def summarize(rows: list[dict]) -> dict:
    buckets: dict[str, dict] = {}
    for b in BUCKETS:
        rows_b = [r for r in rows if r["bucket"] == b]
        buckets[b] = {
            "files": len(rows_b),
            "chars": sum(r["chars"] for r in rows_b),
            "has_fence": sum(r["has_fence"] for r in rows_b),
            "with_operator": sum(bool(r["operator_hits"]) for r in rows_b),
            "unique_post_ids": len({r["post_id"] for r in rows_b if r["post_id"]}),
        }
    return {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "script": "scripts/template_kb/manifest.py",
        "stage": "Stage0 read-only fingerprint; no expression extraction.",
        "buckets": buckets,
        "total": {
            "files": len(rows),
            "chars": sum(r["chars"] for r in rows),
            "has_fence": sum(r["has_fence"] for r in rows),
            "with_operator": sum(bool(r["operator_hits"]) for r in rows),
        },
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--buckets", default=",".join(BUCKETS),
                    help="逗号分隔：reference,posts,articles")
    ap.add_argument("--out-dir", default=str(TEMPLATE_KB_DIR))
    a = ap.parse_args(argv)

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ws = Path(__file__).resolve().parents[2]
    out_dir = Path(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    selected = [b.strip() for b in a.buckets.split(",") if b.strip()]
    unknown = [b for b in selected if b not in BUCKETS]
    if unknown:
        print(f"[error] 未知语料桶: {unknown}; 可选: {list(BUCKETS)}", flush=True)
        return 2

    rows: list[dict] = []
    for bucket in selected:
        root = BUCKETS[bucket]
        if not root.exists():
            print(f"[warn] 桶目录不存在，跳过: {bucket} -> {root}", flush=True)
            continue
        n = 0
        for path in iter_md(bucket, root):
            rows.append(fingerprint(path, bucket, ws))
            n += 1
        print(f"[plan] {bucket}: {n} 篇 <- {root}", flush=True)

    manifest_path = out_dir / "manifest.jsonl"
    with manifest_path.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    summary = summarize(rows)
    summary_path = out_dir / "manifest_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    t = summary["total"]
    print(f"[done] files={t['files']} chars={t['chars']} has_fence={t['has_fence']} "
          f"with_operator={t['with_operator']}", flush=True)
    print(f"[out] {manifest_path}", flush=True)
    print(f"[out] {summary_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
