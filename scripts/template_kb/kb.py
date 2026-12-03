# -*- coding: utf-8 -*-
"""模板知识库（template_kb）公共路径与常量。

Stage0 起所有新脚本共享；运行时不依赖 legacy_core 包（决策 2026-12-03：解耦移植）。
"""
from __future__ import annotations

import re
from pathlib import Path

WS = Path(__file__).resolve().parents[2]

# 运行期产物目录（data/* 已 gitignore，不入库）
TEMPLATE_KB_DIR = WS / "data" / "forum_kb" / "templates"

# 三个只读语料桶
REFERENCE_FORUM = WS / "reference" / "forum"
STAGING_POSTS = WS / "staging" / "forum_import" / "posts" / "regular"
STAGING_ARTICLES = WS / "staging" / "forum_import" / "articles"

BUCKETS: dict[str, Path] = {
    "reference": REFERENCE_FORUM,
    "posts": STAGING_POSTS,
    "articles": STAGING_ARTICLES,
}

# 文件名末尾帖子 ID：`..._<digits>.md`
POST_ID_RE = re.compile(r"_(\d{6,})\.md$")
# 宽口径调用名指纹（白名单过滤留 Stage1）
CALLS_RE = re.compile(r"\b([a-zA-Z_][a-zA-Z_0-9]*)\s*\(")
FENCE_RE = re.compile(r"```")

# 分组字段（与旧管线口径一致）
GROUPS = {"industry", "subindustry", "sector", "market", "country", "exchange"}
# 槽位占位符别名（旧管线 FIELD_SLOTS）
FIELD_SLOTS = {
    "field", "data", "datafield", "data_field", "field1", "input", "x", "a",
    "alpha", "signal", "fundamental", "sentiment", "news_sentiment", "finance_var",
}
KNOWN_BASE_FIELDS = {
    "close", "open", "high", "low", "vwap", "volume", "returns", "cap",
    "assets", "sharesout", "adv20", "eps", "roe",
}
# Decision #3 永久禁令算子（AGENTS.md 红线 2；生产 expr_validator forbidden_ops 同口径）
FORBIDDEN_OPERATORS = {"trade_when", "add", "multiply"}
# 账号当前无权限算子（legacy 旧文档实证「当前账户暂无该算子权限」），**非 Decision #3 策略禁令**。
# 拦截口径与白名单外一致；是否纳入需实时 get_operators 复核本 Gold 账号权限后再定。
NO_PERMISSION_OPERATORS = {"rank_by_side"}
# Decision #3 永久禁令裸二元符号：与函数形式 add(+)/multiply(*) 等价，对齐生产 expr_validator。
# 仅拦二元 +、*；一元负号保留，减法 subtract(-)、除法 divide(/) 不在禁令内。
FORBIDDEN_BINARY_SYMBOLS = {"+", "*"}

# ---------------------------------------------------------------- Stage3b 向量表
# 独立 LanceDB 库目录（与 QA 知识库 lancedb_data 物理分离，不混表）
TEMPLATE_DB_DIR = TEMPLATE_KB_DIR / "lancedb_data"
TEMPLATE_TABLE = "wqb_template_catalog"

# 复用 QA 已固化的本地 BGE 权重（只读引用，不复制权重、不另下模型）
MODEL_NAME = "BAAI/bge-small-zh-v1.5"
MODEL_DIR = WS / "data" / "forum_kb" / "model" / MODEL_NAME.split("/")[-1]
# 与 QA 库同一查询指令，保证建库/查询落在同一嵌入空间
QUERY_INSTRUCTION = "为这个句子生成表示以用于检索相关文章："

# 分类枚举 → 中文标签（嵌入文本与检索展示共用）
CATEGORY_CN = {
    "cross_sectional": "截面排名",
    "time_series": "时序",
    "composite": "复合",
    "group_relative": "组内基准",
    "unary_transform": "一元变换",
    "other": "其他",
}
CLASS_CN = {
    "simple_unary": "一元",
    "two_stage": "两阶",
    "composite_nested": "复合嵌套",
}
HEAT_CN = {
    "consensus": "高共识",
    "shared": "共享",
    "single_source": "长尾",
}


def resolve_model_path() -> str:
    """本地模型目录优先（纯离线）；缺失回退 HF repo id（首次需联网）。"""
    if MODEL_DIR.is_dir() and (MODEL_DIR / "config.json").exists():
        return str(MODEL_DIR)
    return MODEL_NAME
