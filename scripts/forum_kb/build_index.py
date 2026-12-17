# -*- coding: utf-8 -*-
"""构建 WQB 本地知识库向量索引：BGE 嵌入 + LanceDB 混合检索（BM25 + 向量）。

增量建库：表内每行带 content_hash（doc_id/post_id/kind/title/source/text 指纹），
重建时对比旧表 hash，只对新增/变更行重新嵌入，未变行复用旧向量；已删除行从表中
移除。旧表无 content_hash 列（升级迁移）或 --full 时退化为全量重建。

用法:
  python scripts/forum_kb/ingest_official.py          # 先切块（官方层）
  python scripts/forum_kb/build_index.py              # 双表增量重建 + 混合检索自检
  python scripts/forum_kb/build_index.py --only forum # 只重建论坛经验表
  python scripts/forum_kb/build_index.py --full       # 强制全量重嵌（忽略 content_hash）

表：
  wqb_official_guides    ← docs/official_guides 切块 + 管理员原创帖切块
  wqb_forum_experiences  ← data/forum_kb/qa/*.qa.md（LLM 原子化 QA）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

try:  # 兼容两种导入方式
    from .kb_common import (
        DB_DIR,
        FORUM_TABLE,
        MODEL_NAME,
        MODEL_DIR,
        OFFICIAL_DIR,
        OFFICIAL_TABLE,
        QUERY_INSTRUCTION,
        load_qa_docs,
        resolve_model_path,
    )
except ImportError:  # pragma: no cover
    from kb_common import (
        DB_DIR,
        FORUM_TABLE,
        MODEL_NAME,
        MODEL_DIR,
        OFFICIAL_DIR,
        OFFICIAL_TABLE,
        QUERY_INSTRUCTION,
        load_qa_docs,
        resolve_model_path,
    )

META_PATH = DB_DIR / "index_meta.json"


def log(msg: str) -> None:
    print(msg, flush=True)


def load_official_rows() -> list[dict]:
    src = OFFICIAL_DIR / "chunks.jsonl"
    if not src.exists():
        log(f"[official] {src} 不存在，先跑 ingest_official.py")
        return []
    rows = []
    with src.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def load_model():
    from sentence_transformers import SentenceTransformer

    t0 = time.time()
    model = SentenceTransformer(resolve_model_path())
    # 首次从 hub 下载后，把权重固化到项目本地模型目录，供容器挂载与纯离线复用。
    if not MODEL_DIR.exists():
        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        model.save(str(MODEL_DIR))
        log(f"[model] persisted local weights to {MODEL_DIR}")
    log(f"[model] loaded {resolve_model_path()} in {time.time() - t0:.1f}s")
    return model


def encode(model, texts: list[str], batch_size: int = 64):
    t0 = time.time()
    vecs = model.encode(
        texts, batch_size=batch_size, normalize_embeddings=True, show_progress_bar=False
    )
    log(f"[embed] {len(texts)} texts in {time.time() - t0:.1f}s (CPU) dim={vecs.shape[1]}")
    return vecs


def row_hash(r: dict) -> str:
    """行内容指纹：覆盖写入表的所有业务字段，任一变化即视为变更行。"""
    h = hashlib.sha256()
    for k in ("doc_id", "post_id", "kind", "title", "source", "text"):
        h.update(str(r.get(k, "")).encode("utf-8"))
        h.update(b"\x1f")
    return h.hexdigest()


def load_existing_hashes(db, name: str) -> tuple[dict[str, str], bool]:
    """读现有表的 doc_id → content_hash；返回 (hash_map, 是否有 content_hash 列)。

    旧表（增量改造前建的）没有 content_hash 列 → has_hash_col=False，调用方
    退化为全量重建完成一次性迁移。
    """
    if name not in db.list_tables():
        return {}, False
    table = db.open_table(name)
    arrow = table.to_arrow()
    cols = arrow.column_names
    ids = arrow["doc_id"].to_pylist()
    if "content_hash" not in cols:
        return {}, False
    return dict(zip(ids, arrow["content_hash"].to_pylist())), True


def delete_rows(table, doc_ids: list[str], batch: int = 200) -> None:
    """按 doc_id 批量删除；分批避免 SQL 字符串过长。"""
    for i in range(0, len(doc_ids), batch):
        chunk = doc_ids[i : i + batch]
        quoted = ",".join("'" + str(x).replace("'", "''") + "'" for x in chunk)
        table.delete(f"doc_id IN ({quoted})")


def build_table(db, name: str, rows: list[dict], model, incremental: bool = True) -> int:
    import lancedb  # noqa: F401  (确保依赖存在)

    if not rows:
        # 无新数据时清掉陈旧表，避免上一轮的旧索引残留在空库中被检索到。
        if name in db.list_tables():
            db.drop_table(name)
            log(f"[{name}] dropped stale table (no rows)")
        else:
            log(f"[{name}] no rows, skip")
        return 0

    new_by_id = {r["doc_id"]: r for r in rows}
    new_hashes = {doc_id: row_hash(r) for doc_id, r in new_by_id.items()}

    existing_hashes: dict[str, str] = {}
    has_hash_col = False
    if incremental and name in db.list_tables():
        existing_hashes, has_hash_col = load_existing_hashes(db, name)

    full_rebuild = not incremental or not has_hash_col
    if full_rebuild:
        changed = list(new_by_id.values())
        removed: list[str] = []
    else:
        changed = [
            r for doc_id, r in new_by_id.items()
            if existing_hashes.get(doc_id) != new_hashes[doc_id]
        ]
        removed = [doc_id for doc_id in existing_hashes if doc_id not in new_by_id]
        if not changed and not removed:
            log(f"[{name}] up-to-date: {len(new_by_id)} rows, 0 changed (skip embed/rewrite)")
            return len(new_by_id)

    payload = []
    if changed:
        vecs = encode(model, [r["text"] for r in changed])
        for r, v in zip(changed, vecs):
            payload.append(
                {
                    "doc_id": r["doc_id"],
                    "post_id": r.get("post_id", ""),
                    "kind": r.get("kind", ""),
                    "title": r.get("title", ""),
                    "source": r.get("source", ""),
                    "text": r["text"],
                    "content_hash": new_hashes[r["doc_id"]],
                    "vector": v.tolist(),
                }
            )

    if full_rebuild:
        if name in db.list_tables():
            db.drop_table(name)
        table = db.create_table(name, payload)
        reason = "full" if incremental else "forced"
        log(f"[{name}] table rebuilt ({reason}): {table.count_rows()} rows, embedded {len(changed)}")
    else:
        table = db.open_table(name)
        if removed:
            delete_rows(table, removed)
        if payload:
            (
                table.merge_insert("doc_id")
                .when_matched_update_all()
                .when_not_matched_insert_all()
                .execute(payload)
            )
        log(
            f"[{name}] incremental: embedded {len(changed)}, removed {len(removed)}, "
            f"total {table.count_rows()} rows"
        )
    if not create_fts(table, name):
        log(f"[{name}] WARN FTS unavailable; hybrid falls back to vector-only")
    return table.count_rows()


def create_fts(table, name: str) -> bool:
    """中文 BM25：默认 simple 分词器会把整句中文当成一个 token（中文查询零命中），
    改用 ngram(2,3) 字符二元/三元组索引；失败再退回 create_fts_index。"""
    try:
        from lancedb.index import FTS

        table.create_index(
            "text",
            config=FTS(base_tokenizer="ngram", ngram_min_length=2, ngram_max_length=3),
            replace=True,
        )
        log(f"[{name}] FTS index created (ngram 2-3, 中文字符级 BM25)")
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


def hybrid_query(table, model, q: str, limit: int = 3):
    qv = model.encode([QUERY_INSTRUCTION + q], normalize_embeddings=True)[0].tolist()
    try:
        return table.search(query_type="hybrid").text(q).vector(qv).limit(limit).to_list()
    except Exception as exc:  # noqa: BLE001
        log(f"  [hybrid] fallback vector-only: {exc!r}")
        return table.search(qv).limit(limit).to_list()


def verify(model, official_rows: int, forum_rows: int) -> None:
    import lancedb

    db = lancedb.connect(str(DB_DIR))
    checks = [
        (OFFICIAL_TABLE, "D1 回测的 Turnover 与 Sharpe 门限", "官方准则"),
        (OFFICIAL_TABLE, "Power Pool 提交主题限制 与 Prod Correlation", "官方准则"),
        (FORUM_TABLE, "Turnover 偏高用什么算子平滑", "论坛经验"),
        (FORUM_TABLE, "MCP 启动握手超时怎么办", "论坛经验"),
        (FORUM_TABLE, "论坛帖子怎么增量爬取", "论坛经验"),
    ]
    for tname, q, tag in checks:
        if tname not in db.list_tables():
            log(f"\n=== [{tag}] {tname} 不存在，跳过: {q}")
            continue
        table = db.open_table(tname)
        res = hybrid_query(table, model, q, limit=3)
        log(f"\n=== [{tag}] {q} ===")
        for r in res:
            score = r.get("_relevance_score", r.get("_distance"))
            txt = (r.get("text") or "").replace("\n", " ")
            log(f"  - id={r.get('doc_id')} kind={r.get('kind')} score={score} :: {txt[:80]}")
    log(f"\n[verify] official_rows={official_rows} forum_rows={forum_rows}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["all", "official", "forum"], default="all")
    ap.add_argument("--full", action="store_true", help="强制全量重嵌（忽略 content_hash 增量）")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    import lancedb

    DB_DIR.mkdir(parents=True, exist_ok=True)
    model = load_model()
    db = lancedb.connect(str(DB_DIR))

    n_off = n_for = 0
    if a.only in ("all", "official"):
        n_off = build_table(db, OFFICIAL_TABLE, load_official_rows(), model, incremental=not a.full)
    if a.only in ("all", "forum"):
        n_for = build_table(db, FORUM_TABLE, load_qa_docs(), model, incremental=not a.full)

    meta = {
        "built_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "model": MODEL_NAME,
        "dim": 512,
        "tables": {OFFICIAL_TABLE: n_off, FORUM_TABLE: n_for},
    }
    if a.only == "forum" and META_PATH.exists():
        old = json.loads(META_PATH.read_text(encoding="utf-8"))
        old.setdefault("tables", {})[FORUM_TABLE] = n_for
        old["built_at"] = meta["built_at"]
        meta = old
    META_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"[meta] {META_PATH}")

    if a.only == "all":
        verify(model, n_off, n_for)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
