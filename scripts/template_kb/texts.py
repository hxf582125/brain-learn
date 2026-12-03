# -*- coding: utf-8 -*-
"""Stage3b · 模板条目 → 向量表行 / 检索文本 / 结构化过滤纯函数。

不依赖 lancedb / torch，便于单测；建表与检索在 build_index / retriever 调用。
"""
from __future__ import annotations

import json

try:
    from .kb import CATEGORY_CN, CLASS_CN, HEAT_CN
except ImportError:  # pragma: no cover
    from kb import CATEGORY_CN, CLASS_CN, HEAT_CN


def compose_text(tpl: dict) -> str:
    """构造进向量库的检索文本：骨架公式 + 算子 + 中文结构标签 + 来源/新旧。

    公式骨架含英文算子与符号；中文族/类/热度标签补语义层，FTS ngram 同时覆盖
    英文算子 token 与中文字符。economic_idea 无回测证据前为空，不杜撰经济假设。
    """
    ops = tpl.get("operator_list", []) or []
    cat = tpl.get("category") or "other"
    cls = tpl.get("template_class") or ""
    heat = tpl.get("heat") or ""
    legacy = tpl.get("legacy_overlap")
    idea = (tpl.get("economic_idea") or "").strip()

    lines = [
        f"骨架公式: {tpl.get('skeleton', '')}",
        "算子: " + " ".join(ops),
        f"结构族: {CATEGORY_CN.get(cat, cat)}",
    ]
    if cls:
        lines.append(f"复杂度: {CLASS_CN.get(cls, cls)}")
    if heat:
        lines.append(f"热度: {HEAT_CN.get(heat, heat)}")
    lines.append(f"来源侧: {tpl.get('source_side', '')} 字段类型: {tpl.get('field_type', '')}")
    lines.append("旧目录重合" if legacy else "新骨架")
    if idea:
        lines.append(f"经济假设: {idea}")
    return "\n".join(lines)


def to_row(tpl: dict) -> dict:
    """catalog 条目 → 向量表 payload（向量由建表脚本后补）。"""
    ops = tpl.get("operator_list", []) or []
    return {
        "template_id": tpl["template_id"],
        "skeleton": tpl["skeleton"],
        "operator_list": json.dumps(ops, ensure_ascii=False),
        "category": tpl.get("category") or "other",
        "template_class": tpl.get("template_class") or "",
        "heat": tpl.get("heat") or "",
        "source_side": tpl.get("source_side") or "",
        "field_type": tpl.get("field_type") or "",
        "legacy_overlap": "yes" if tpl.get("legacy_overlap") else "no",
        "risk_review": json.dumps(tpl.get("risk_review", []) or [], ensure_ascii=False),
        "origins_count": len(tpl.get("origins", []) or []),
        "text": compose_text(tpl),
    }


def _ops_of(row: dict) -> list[str]:
    try:
        return json.loads(row.get("operator_list") or "[]")
    except json.JSONDecodeError:
        return []


def matches_filter(
    row: dict,
    operator: str | None = None,
    category: str | None = None,
    heat: str | None = None,
    source_side: str | None = None,
    legacy: str | None = None,
) -> bool:
    """Python 侧结构化过滤（LanceDB where 不便对 JSON 数组算子做精确匹配）。"""
    if operator and operator not in _ops_of(row):
        return False
    if category and row.get("category") != category:
        return False
    if heat and row.get("heat") != heat:
        return False
    if source_side and row.get("source_side") != source_side:
        return False
    if legacy and row.get("legacy_overlap") != legacy:
        return False
    return True
