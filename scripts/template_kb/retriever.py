# -*- coding: utf-8 -*-
"""Stage3b · 模板检索：LanceDB 混合召回 + 结构化过滤 + 结果格式化。

CLI（search.py）与 MCP 工具（forum_kb/server.py 的 search_wqb_templates）共用；
不回测、不提交，只返回骨架结构与溯源计数。
"""
from __future__ import annotations

import json
import sys

try:
    from . import embedding
    from .kb import CATEGORY_CN, HEAT_CN, TEMPLATE_DB_DIR, TEMPLATE_TABLE
    from .texts import matches_filter
except ImportError:  # pragma: no cover
    import embedding
    from kb import CATEGORY_CN, HEAT_CN, TEMPLATE_DB_DIR, TEMPLATE_TABLE
    from texts import matches_filter

_table = None
_table_sig = None

# 纯结构化筛选全表拉取上限（目录增长后的内存保护）
FULL_SCAN_CAP = 5000


def _log(msg: str) -> None:
    """诊断日志：只写 stderr。MCP stdio/HTTP 下 stdout 归协议，写入即污染。"""
    print(f"[template_kb] {msg}", file=sys.stderr, flush=True)


def _meta_sig():
    """模板索引版本签名：index_meta.json 的 built_at + 文件 mtime_ns。

    template_kb/build_index.py 每次建表都会重写 index_meta.json；签名变化即重载表。
    文件缺失返回哨兵（先起服务、后建索引时首次出现也能触发重载）。
    """
    meta = TEMPLATE_DB_DIR / "index_meta.json"
    try:
        st = meta.stat()
        data = json.loads(meta.read_text(encoding="utf-8"))
        return (data.get("built_at"), st.st_mtime_ns)
    except Exception:  # noqa: BLE001 - 缺失 / 损坏都按无 meta 处理
        return ("missing",)


def _open_table():
    """懒加载 LanceDB 连接与模板表；表不存在返回 None（下次调用会重试）。

    关键点：
    - lancedb 0.41.0 的 ``list_tables()`` 返回有状态迭代器 ``TableListing``（无 len、
      迭代即消耗），必须先 ``set()`` 物化再做成员判断，否则 ``in`` 结果随调用次序漂移。
    - 失败**不落负缓存**：旧实现 ``_table = False`` 会把一次瞬时故障（表未建/目录未挂载/
      索引重建间隙）永久固化成进程期 0 召回，且无任何日志。改为每次返回 None 让下次
      调用重连自愈。
    - 模板表重建（build_index.py 重写 index_meta.json）后按签名自动重载，无需重启容器。
    """
    global _table, _table_sig
    sig = _meta_sig()
    if _table is None or (_table_sig is not None and sig != _table_sig):
        import lancedb

        db = lancedb.connect(str(TEMPLATE_DB_DIR))
        names = set(db.list_tables())
        if TEMPLATE_TABLE in names:
            _table = db.open_table(TEMPLATE_TABLE)
            _table_sig = sig
        else:
            _log(f"模板表 {TEMPLATE_TABLE} 不存在于 {TEMPLATE_DB_DIR}（现有表: {sorted(names)}），本次返回空")
            return None
    return _table or None


def _hybrid(table, query: str, qv: list[float], limit: int) -> list[dict]:
    try:
        return table.search(query_type="hybrid").text(query).vector(qv).limit(limit).to_list()
    except Exception as exc:  # noqa: BLE001
        # 旧实现静默 pass：FTS 挂了只会表现为"召回变差/变空"，无任何可查信号。
        _log(f"hybrid 检索失败，降级纯向量: {type(exc).__name__}: {exc}")
    try:
        rows = table.search(qv).limit(limit).to_list()
        _log("已降级为纯向量检索（无词法通道）")
        return rows
    except Exception as exc:  # noqa: BLE001
        _log(f"纯向量检索同样失败，返回空: {type(exc).__name__}: {exc}")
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

    # 通用兜底：语义/词法双通道召回为空，但存在结构化过滤条件时，退化为全表扫描
    # 按过滤条件捞取（FULL_SCAN_CAP 保护），保证 operator=/category= 等结构化检索
    # 在向量与 FTS 均异常或未建时仍可用，而非直接空结果。
    if not out and (operator or category or heat or source_side or legacy):
        _log("语义召回为空，触发结构化全表扫描兜底")
        rows = table.search().limit(FULL_SCAN_CAP).to_list()
        out = _collect(rows, top_k, operator, category, heat, source_side, legacy)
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
