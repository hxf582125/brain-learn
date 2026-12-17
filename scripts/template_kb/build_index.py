# -*- coding: utf-8 -*-
"""Stage3b · 模板目录独立向量表：BGE 嵌入 + LanceDB 混合检索（FTS + 向量）。

输入 `catalog_classified.jsonl`（Stage3a 分类干净池），输出独立 DB 目录
`data/forum_kb/templates/lancedb_data/`，表 `wqb_template_catalog`。
不回测、不提交；表重建后重写 index_meta.json，server 端按签名自动重载（无需重启）。

用法:
  python scripts/template_kb/build_index.py            # 建表 + 冒烟自检
  python scripts/template_kb/build_index.py --no-verify
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

try:
    from . import embedding
    from .kb import MODEL_NAME, TEMPLATE_DB_DIR, TEMPLATE_TABLE
    from .texts import to_row
except ImportError:  # pragma: no cover
    import embedding
    from kb import MODEL_NAME, TEMPLATE_DB_DIR, TEMPLATE_TABLE
    from texts import to_row


def log(msg: str) -> None:
    print(msg, flush=True)


def load_rows(catalog: Path) -> list[dict]:
    if not catalog.exists():
        log(f"[load] 目录不存在: {catalog}")
        return []
    rows = [json.loads(line) for line in catalog.open(encoding="utf-8") if line.strip()]
    return [to_row(t) for t in rows if not t.get("degenerate")]


def encode(model, texts: list[str], batch_size: int = 64):
    import time as _t

    t0 = _t.time()
    vecs = embedding.encode_texts(model, texts, batch_size=batch_size)
    log(f"[embed] {len(texts)} texts in {_t.time() - t0:.1f}s (CPU) dim={vecs.shape[1]}")
    return vecs


def create_fts(table, name: str) -> bool:
    try:
        from lancedb.index import FTS

        table.create_index(
            "text",
            config=FTS(base_tokenizer="ngram", ngram_min_length=2, ngram_max_length=3),
            replace=True,
        )
        log(f"[{name}] FTS index created (ngram 2-3)")
        return True
    except Exception as exc:  # noqa: BLE001
        log(f"[{name}] ngram FTS failed: {exc!r}")
    try:
        table.create_fts_index("text", replace=True)
        log(f"[{name}] FTS index created (fallback simple tokenizer)")
        return True
    except Exception as exc:  # noqa: BLE001
        log(f"[{name}] WARN fts index failed: {exc!r}")
    return False


def build_table(db, name: str, rows: list[dict], model) -> tuple[int, int]:
    import lancedb  # noqa: F401  确保依赖存在

    if not rows:
        if name in db.list_tables():
            db.drop_table(name)
            log(f"[{name}] dropped stale table (no rows)")
        else:
            log(f"[{name}] no rows, skip")
        return 0, 0
    vecs = encode(model, [r["text"] for r in rows])
    dim = int(vecs.shape[1])
    payload = [{**r, "vector": v.tolist()} for r, v in zip(rows, vecs)]
    if name in db.list_tables():
        db.drop_table(name)
    table = db.create_table(name, payload)
    log(f"[{name}] table created: {table.count_rows()} rows")
    create_fts(table, name)
    return table.count_rows(), dim


def hybrid_query(table, model, q: str, limit: int = 5) -> list[dict]:
    qv = embedding.encode_query(model, q)
    try:
        return table.search(query_type="hybrid").text(q).vector(qv).limit(limit).to_list()
    except Exception as exc:  # noqa: BLE001
        log(f"  [hybrid] fallback vector-only: {exc!r}")
        return table.search(qv).limit(limit).to_list()


def verify(model, rows: int) -> None:
    import lancedb

    db = lancedb.connect(str(TEMPLATE_DB_DIR))
    if TEMPLATE_TABLE not in db.list_tables():
        log(f"\n[verify] {TEMPLATE_TABLE} 不存在，跳过冒烟")
        return
    table = db.open_table(TEMPLATE_TABLE)
    checks = [
        "截面排名 动量反转",
        "时序均值平滑 波动",
        "group_rank 组内排序",
        "ts_delta 变化率",
        "group_neutralize 行业中性化",
    ]
    for q in checks:
        res = hybrid_query(table, model, q, limit=3)
        log(f"\n=== 冒烟: {q} ===")
        if not res:
            log("  (无命中)")
            continue
        for r in res:
            score = r.get("_relevance_score", r.get("_distance"))
            log(f"  - {r.get('template_id')} score={score} :: {r.get('skeleton')}")
    log(f"\n[verify] rows={rows}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--catalog", default=str(TEMPLATE_DB_DIR.parent / "catalog_classified.jsonl"))
    ap.add_argument("--no-verify", action="store_true")
    a = ap.parse_args(argv)

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import lancedb

    TEMPLATE_DB_DIR.mkdir(parents=True, exist_ok=True)
    model = embedding.get_model()
    db = lancedb.connect(str(TEMPLATE_DB_DIR))

    rows = load_rows(Path(a.catalog))
    n, dim = build_table(db, TEMPLATE_TABLE, rows, model)

    meta = {
        "built_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "model": MODEL_NAME,
        "dim": dim,
        "table": TEMPLATE_TABLE,
        "rows": n,
        "source_catalog": str(Path(a.catalog).name),
    }
    (TEMPLATE_DB_DIR / "index_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    log(f"[meta] {TEMPLATE_DB_DIR / 'index_meta.json'}")

    if not a.no_verify:
        verify(model, n)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
