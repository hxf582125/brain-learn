# -*- coding: utf-8 -*-
"""Stage3b · 模板检索：LanceDB 混合召回 + 结构化过滤 + 结果格式化。

CLI（search.py）与 MCP 工具（forum_kb/server.py 的 search_wqb_templates）共用；
不回测、不提交，只返回骨架结构与溯源计数。
"""
from __future__ import annotations

import json

try:
    from . import embedding
    from .kb import CATEGORY_CN, HEAT_CN, TEMPLATE_DB_DIR, TEMPLATE_TABLE
    from .texts import matches_filter
except ImportError:  # pragma: no cover
    import embedding
    from kb import CATEGORY_CN, HEAT_CN, TEMPLATE_DB_DIR, TEMPLATE_TABLE
    from texts import matches_filter

_table = None

# 纯结构化筛选全表拉取上限（目录增长后的内存保护）
FULL_SCAN_CAP = 5000


def _open_table():
    """懒加载 LanceDB 连接与模板表；表不存在返回 None。"""
    global _table
    if _table is None:
        import lancedb

        db = lancedb.connect(str(TEMPLATE_DB_DIR))
        if TEMPLATE_TABLE in db.list_tables():
            _table = db.open_table(TEMPLATE_TABLE)
        else:
            _table = False  # 显式标记表不存在，避免每次重试连接
    return _table or None


def _hybrid(table, query: str, qv: list[float], limit: int) -> list[dict]:
    try:
        return table.search(query_type="hybrid").text(query).vector(qv).limit(limit).to_list()
    except Exception:  # noqa: BLE001
        try:
            return table.search(qv).limit(limit).to_list()
        except Exception:  # noqa: BLE001
            return []


def _collect(rows: list[dict], top_k: int, operator, category, heat,
              source_side, legacy) -> list[dict]:
    out: list[dict] = []
    for r in rows:
        if not matches_filter(r, operator, category, heat, source_side, legacy):
            continue
        ops = []
        try:
            ops = json.loads(r.get("operator_list") or "[]")
        except json.JSONDecodeError:
            pass
        risk = []
        try:
            risk = json.loads(r.get("risk_review") or "[]")
        except json.JSONDecodeError:
            pass
        out.append(
            {
                "template_id": r.get("template_id"),
                "skeleton": r.get("skeleton"),
                "operators": ops,
                "category": r.get("category"),
                "heat": r.get("heat"),
                "source_side": r.get("source_side"),
                "field_type": r.get("field_type"),
                "legacy_overlap": r.get("legacy_overlap"),
                "origins_count": r.get("origins_count"),
                "risk_review": risk,
                "score": r.get("_relevance_score", r.get("_distance")),
            }
        )
        if len(out) >= top_k:
            break
    return out


def search(
    query: str,
    operator: str | None = None,
    category: str | None = None,
    heat: str | None = None,
    source_side: str | None = None,
    legacy: str | None = None,
    top_k: int = 10,
) -> list[dict]:
    """混合召回后按结构化条件二次过滤。

    legacy: "yes" 仅旧目录重合 / "no" 仅新骨架；其余不过滤。
    返回命中行列表（含 score 与结构化字段），按相关度排序。
    过滤后不足 top_k 时梯度放大召回池重查，避免条件叠加时提前空结果。
    """
    table = _open_table()
    if table is None:
        return []
    pool = max(top_k * 3, 30)
    q = query.strip()
    qv: list[float] | None = None
    if q:
        model = embedding.get_model()
        qv = embedding.encode_query(model, q)

    out: list[dict] = []
    for _attempt in range(3):
        if q:
            rows = _hybrid(table, q, qv or [], pool)
        else:
            rows = table.search().limit(min(pool, FULL_SCAN_CAP)).to_list()
        out = _collect(rows, top_k, operator, category, heat, source_side, legacy)
        if len(out) >= top_k or _attempt == 2:
            break
        pool *= 2
    return out


def format_rows(rows: list[dict], query: str = "") -> str:
    if not rows:
        return "⚠️ 未匹配到模板骨架（表未建或无命中）。"
    head = f"🧩 【Alpha 模板骨架库】检索结果（{len(rows)} 条）"
    if query:
        head += f" · 查询: {query}"
    out = [head, ""]
    for i, r in enumerate(rows):
        cat = CATEGORY_CN.get(r["category"], r["category"])
        heat = HEAT_CN.get(r["heat"], r["heat"])
        legacy = "旧目录重合" if r["legacy_overlap"] == "yes" else "新骨架"
        risk = f" · 待复核: {','.join(r['risk_review'])}" if r["risk_review"] else ""
        out.append(f"【模板 {i + 1} | {cat} | {heat} | {legacy} | 来源 {r['origins_count']}{risk}】")
        out.append(f"骨架: {r['skeleton']}")
        out.append(f"算子: {', '.join(r['operators'])}")
        out.append("=" * 40)
    return "\n".join(out)
