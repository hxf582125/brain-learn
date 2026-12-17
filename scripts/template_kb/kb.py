# -*- coding: utf-8 -*-
"""模板知识库（template_kb）公共路径与常量。

Stage0 起所有新脚本共享；运行时不依赖 legacy_core 包（决策 2026-12-03：解耦移植）。
"""
from __future__ import annotations

import re
import sys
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

# ---------------------------------------------------------------- 共享 BGE 模型单例（与 QA 库共用）
# 模型名 / 权重目录 / 查询指令的唯一真源在 forum_kb.kb_common；template_kb 只做
# re-export，避免两份常量副本漂移（换模型、改指令前缀只改一处即可）。
_SCRIPTS_ROOT = Path(__file__).resolve().parents[1]  # scripts/


def load_kb_common():
    """定位进程内已加载的 kb_common（或统一以 `kb_common` 模块名加载）。

    同一文件被加载成两个模块对象（`kb_common` vs `forum_kb.kb_common`）会各持
    一份 BGE 单例，等于没合并；这里优先复用 sys.modules 里已存在的那个，保证
    server.py 与 template_kb 拿到同一模块对象、同一模型实例。
    """
    for name in ("kb_common", "forum_kb.kb_common", "scripts.forum_kb.kb_common"):
        mod = sys.modules.get(name)
        if mod is not None:
            return mod
    forum_kb_dir = str(_SCRIPTS_ROOT / "forum_kb")
    if forum_kb_dir not in sys.path:
        sys.path.insert(0, forum_kb_dir)
    import kb_common

    return kb_common


_kb_common = load_kb_common()
MODEL_NAME = _kb_common.MODEL_NAME
MODEL_DIR = _kb_common.MODEL_DIR
QUERY_INSTRUCTION = _kb_common.QUERY_INSTRUCTION
resolve_model_path = _kb_common.resolve_model_path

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
