# -*- coding: utf-8 -*-
"""单字段一元变换模板的静态校验与骨架归一（自 legacy forum_template_audit 移植）。

解耦口径：校验走本包 validator；算子白名单 = supported_functions ∩ 全算子模板库调用名，
再剔除 Decision#3 违禁算子与 vec_/regression。不 import legacy_core 包。
"""
from __future__ import annotations

import hashlib
import math
import re
from pathlib import Path
from typing import Any, Callable, Optional

try:
    from .kb import (
        CALLS_RE,
        FORBIDDEN_BINARY_SYMBOLS,
        FORBIDDEN_OPERATORS,
        FIELD_SLOTS,
        GROUPS,
        KNOWN_BASE_FIELDS,
        NO_PERMISSION_OPERATORS,
        WS,
    )
    from .validator import supported_functions, verify
except ImportError:  # pragma: no cover
    from kb import CALLS_RE, FORBIDDEN_BINARY_SYMBOLS, FORBIDDEN_OPERATORS, FIELD_SLOTS, GROUPS, KNOWN_BASE_FIELDS, NO_PERMISSION_OPERATORS, WS
    from validator import supported_functions, verify

# 字段族前缀（单数据集识别用）
FIELD_FAMILY_RE = re.compile(r"(?:mdl|anl|fnd|oth|rsk|nws|snt|pv|opt|mcr)\d+_", re.I)
# 全算子模板库（只读参照，提取调用名种子；不复制其代码）
ALL_OPERATOR_TEMPLATES = WS / "legacy_core" / "Core" / "factor" / "templates" / "all_operator_templates.py"

_allowed_cache: Optional[set[str]] = None


def field_family(field: Optional[str]) -> Optional[str]:
    """把单字段归到数据集族；抽象槽位别名返回 None（不参与跨族判定）。

    - FIELD_SLOTS 别名（x/a/data/field/signal…）：抽象槽，忽略；
    - KNOWN_BASE_FIELDS：行情基础族 ``base``；
    - ``mdl110_`` 等前缀：取前缀（去掉尾下划线）为族 key；
    - 其余具名字段：保守视为独立族 ``other:<field>``。
    """
    if not field:
        return None
    if field.lower() in FIELD_SLOTS:
        return None
    if field.lower() in KNOWN_BASE_FIELDS:
        return "base"
    m = FIELD_FAMILY_RE.match(field)
    if m:
        return m.group(0).rstrip("_").lower()
    return "other:" + field.lower()


def _ast_depth(node) -> int:
    """递归算 AST 嵌套深度；叶子节点 1，兼容 ASTNode、参数 dict 两种 children 形态。"""
    if node is None:
        return 0
    if isinstance(node, dict):
        # 形参节点：{'type': ..., 'value': <子 ASTNode>}
        if "value" in node:
            return _ast_depth(node["value"])
        children = node.get("children")
    else:
        children = getattr(node, "children", None)
    if not children:
        return 1
    depths = [_ast_depth(c) for c in children]
    return 1 + max(depths, default=0)


def _forbidden_binop_op(node) -> Optional[str]:
    """递归查找 Decision #3 违禁二元符号（+、*）。

    对齐生产 ``expr_validator``：仅 AST 二元节点命中 ``+``/``*`` 即返回该符号；
    一元负号（unop ``-``）保留方向位不拦，``-``/``/`` 二元运算放行。兼容 ASTNode
    与形参 dict 两种节点形态。
    """
    if node is None:
        return None
    if isinstance(node, dict):
        if "value" in node:
            return _forbidden_binop_op(node["value"])
        children = node.get("children")
    else:
        children = getattr(node, "children", None)
        if getattr(node, "node_type", None) == "binop":
            value = node.value
            op = value.get("op") if isinstance(value, dict) else value
            if op in FORBIDDEN_BINARY_SYMBOLS:
                return op
    for child in (children or []):
        hit = _forbidden_binop_op(child)
        if hit:
            return hit
    return None


def build_allowed_operators() -> set[str]:
    """算子白名单：本地签名字典 ∩ 全算子模板库调用名，剔除策略违禁/无权限/向量/回归。"""
    global _allowed_cache
    if _allowed_cache is not None:
        return _allowed_cache
    library_calls: set[str] = set()
    if ALL_OPERATOR_TEMPLATES.exists():
        text = ALL_OPERATOR_TEMPLATES.read_text(encoding="utf-8-sig", errors="replace")
        library_calls = set(CALLS_RE.findall(text))
    allowed = set(supported_functions) & library_calls
    allowed -= FORBIDDEN_OPERATORS
    allowed -= NO_PERMISSION_OPERATORS
    allowed -= {n for n in allowed if n.startswith("vec_") or "regression" in n}
    _allowed_cache = allowed
    return allowed


def count_calls(formula: str) -> tuple[int, int]:
    without_strings = re.sub(r'"[^"\n]*"|\'[^\'\n]*\'', '"STRING"', formula)
    function_count = len(CALLS_RE.findall(without_strings))
    symbols = len(re.findall(r">=|<=|==|!=|&&|\|\||[+\-*/<>]", without_strings))
    return function_count, function_count + symbols


# ---------------------------------------------------------------- 参数域 AST 检查

def _number(node) -> Optional[float]:
    if node.node_type == "number" and isinstance(node.value, (int, float)) and math.isfinite(node.value):
        return node.value
    if node.node_type == "operator" and node.value == "-" and len(node.children) == 1:
        child = _number(node.children[0])
        return -child if child is not None else None
    return None


def strict_parameter_check(ast) -> Optional[str]:
    """补足本地 parser 宽松的参数域；未知规则保守隔离，不猜签名。返回错误原因或 None。"""

    def number(node, integer=False, positive=False, nonnegative=False):
        value = _number(node)
        return value is not None and (not integer or value == int(value)) and \
            (not positive or value > 0) and (not nonnegative or value >= 0)

    def group(node):
        if node.node_type == "category":
            return node.value in GROUPS
        if node.node_type == "function" and node.value == "densify":
            return len(node.children) == 1 and group(node.children[0]["value"])
        if node.node_type == "function" and node.value in {"bucket", "group_cartesian_product"}:
            return visit(node) is None
        return False

    def visit(node) -> Optional[str]:
        if node is None:
            return "MISSING_AST"
        if node.node_type != "function":
            for child in node.children:
                issue = visit(child)
                if issue:
                    return issue
            return None
        name = node.value
        arguments = [child["value"] for child in node.children]
        keywords = {child["name"]: child["value"] for child in node.children if child.get("type") == "named"}
        positional = [child["value"] for child in node.children if child.get("type") == "positional"]

        if name.startswith("ts_"):
            if name == "ts_step":
                if len(arguments) != 1 or not numeric(arguments[0], integer=True, positive=True):
                    return "TS_STEP_POSITIVE_INTEGER"
            else:
                window_index = 2 if name in {"ts_corr", "ts_covariance"} else 1
                window = arguments[window_index] if len(arguments) > window_index else keywords.get("d")
                if window is None or not numeric(window, integer=True, positive=True):
                    return "TS_WINDOW_POSITIVE_INTEGER:" + name
                if name == "ts_returns" and len(arguments) != 2:
                    return "TS_RETURNS_MODE_UNVERIFIED"
                if name == "ts_quantile" and len(arguments) == 3:
                    if arguments[2].node_type != "string" or arguments[2].value not in {"gaussian", "uniform", "cauchy"}:
                        return "QUANTILE_DRIVER_UNVERIFIED"
                if name == "ts_decay_linear" and len(arguments) == 3 and arguments[2].node_type != "boolean":
                    return "TS_DECAY_DENSE_BOOLEAN"
                if name in {"ts_rank", "ts_scale"} and len(arguments) == 3 and not numeric(arguments[2]):
                    return "TS_CONSTANT_LITERAL_NUMBER"
        elif name.startswith("group_"):
            if name == "group_cartesian_product":
                if len(arguments) != 2 or not all(group(arg) for arg in arguments):
                    return "GROUP_PRODUCT_REQUIRES_TWO_GROUPS"
            elif name == "group_mean":
                if len(arguments) != 3 or not numeric(arguments[1], positive=True) or not group(arguments[2]):
                    return "GROUP_MEAN_POSITIVE_CONSTANT_WEIGHT_AND_GROUP"
            elif name == "group_backfill":
                if len(arguments) not in {3, 4} or not group(arguments[1]) or not numeric(arguments[2], integer=True, positive=True):
                    return "GROUP_BACKFILL_GROUP_AND_POSITIVE_WINDOW"
                if len(arguments) == 4 and not numeric(arguments[3], positive=True):
                    return "GROUP_BACKFILL_STD_POSITIVE"
            elif len(arguments) != 2 or not group(arguments[1]):
                return "GROUP_PARAMETER_REQUIRED:" + name
        elif name == "kth_element":
            if len(arguments) != 3 or not all(numeric(arg, integer=True, positive=True) for arg in arguments[1:]) \
                    or number(arguments[2]) > number(arguments[1]):
                return "KTH_POSITIVE_INTEGER_D_AND_K"
        elif name == "bucket":
            if len(positional) != 1 or set(keywords) != {"range"} or keywords["range"].node_type != "string":
                return "BUCKET_RANGE_REQUIRED"
            try:
                start, stop, step = map(float, keywords["range"].value.split(","))
            except (TypeError, ValueError):
                return "BUCKET_RANGE_THREE_NUMBERS"
            if not all(math.isfinite(v) for v in (start, stop, step)) or step <= 0 or stop <= start:
                return "BUCKET_RANGE_INVALID"
        elif name == "quantile":
            if len(arguments) > 1 and (arguments[1].node_type != "string" or arguments[1].value not in {"gaussian", "uniform", "cauchy"}):
                return "QUANTILE_DRIVER_UNVERIFIED"
            if len(arguments) > 2 and not numeric(arguments[2], positive=True):
                return "QUANTILE_SIGMA_POSITIVE"
        elif name == "normalize":
            if len(arguments) > 1 and arguments[1].node_type != "boolean":
                return "NORMALIZE_BOOLEAN"
            if len(arguments) > 2 and not numeric(arguments[2], nonnegative=True):
                return "NORMALIZE_LIMIT_NONNEGATIVE"
        elif name == "scale":
            if not all(numeric(arg, nonnegative=True) for arg in arguments[1:]):
                return "SCALE_LITERAL_NONNEGATIVE"
        elif name in {"rank", "hump", "tail"}:
            if not all(numeric(arg) for arg in arguments[1:]):
                return "OPTIONAL_LITERAL_NUMERIC_PARAMETER:" + name
            if name in {"rank", "hump"} and len(arguments) > 1 and not numeric(arguments[1], nonnegative=True):
                return "OPTIONAL_PARAMETER_NONNEGATIVE:" + name
        elif name in {"abs", "days_from_last_change", "densify", "inverse", "last_diff_value", "log",
                      "max", "min", "pasteurize", "sign", "sqrt", "zscore"}:
            if name == "last_diff_value" and (len(arguments) != 2 or not numeric(arguments[1], integer=True, positive=True)):
                return "LAST_DIFF_POSITIVE_INTEGER_WINDOW"
        else:
            return "NO_EXPLICIT_PARAMETER_RULE:" + name
        for argument in arguments:
            issue = visit(argument)
            if issue:
                return issue
        return None

    def numeric(node, integer=False, positive=False, nonnegative=False):
        return number(node, integer, positive, nonnegative)

    return visit(ast)


# ---------------------------------------------------------------- 骨架归一

def canonical_skeleton(formula: str) -> str:
    """字段槽/分组/数字/字符串归一为骨架，并压掉空白；与旧 catalog 哈希口径可比。

    骨架占位符用 `{field}`（对齐旧 224 骨架），分组名→GROUP，数字→N，串→PARAM_STRING。
    前导负号显式保留：``-rank({field})`` 与 ``rank({field})`` 方向相反，不得并为同一骨架。
    """
    skeleton = re.sub(r"\b(?:industry|subindustry|sector|market|country|exchange)\b", "GROUP", formula)
    skeleton = re.sub(r'"[^"\n]*"|\'[^\'\n]*\'', "PARAM_STRING", skeleton)
    skeleton = re.sub(r"(?<![\w.])\d+(?:\.\d+)?", "N", skeleton)
    skeleton = re.sub(r"\s+", "", skeleton)
    skeleton = skeleton.replace("audit_field", "{field}")
    return skeleton


def skeleton_hash(skeleton: str) -> str:
    return hashlib.sha256(skeleton.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- 主校验

def strict_unary(
    fragment: dict,
    verify_fn: Callable[[str], dict[str, Any]] = verify,
    allowed: Optional[set[str]] = None,
) -> tuple[Optional[dict], Optional[str]]:
    """返回 (payload, None) 成功；(None, reason) 拒绝。payload 含 formula/skeleton/计数/field。"""
    allowed = allowed or build_allowed_operators()
    raw = fragment["raw_expression"]
    formula = re.sub(r"^\s*(?:>\s*|[-*]\s+|\d+[.)]\s+)+", "", raw).strip()
    formula = re.sub(r"^(?:模板|表达式|formula|template)\s*[:：]\s*", "", formula, flags=re.I)
    assign = re.match(r"^([A-Za-z_]\w*)\s*=(?!=)\s*(.+)$", formula, re.S)
    if assign:
        formula = assign[2]

    calls = CALLS_RE.findall(formula)
    if set(calls) & FORBIDDEN_OPERATORS:
        return None, "FORBIDDEN_OPERATOR"
    if set(calls) & NO_PERMISSION_OPERATORS:
        return None, "NO_PERMISSION_OPERATOR:" + ",".join(sorted(set(calls) & NO_PERMISSION_OPERATORS))
    if set(calls) - allowed:
        return None, "UNKNOWN_OR_UNAPPROVED_OR_NON_UNARY_OPERATOR:" + ",".join(sorted(set(calls) - allowed))
    if not calls:
        return None, "PURE_CONCEPT_OR_NO_OPERATOR"
    if any(term in formula for term in ("import ", "def ", "np.", "pd.", "requests.", "lambda", "\\", "```")):
        return None, "NON_FAST_EXPRESSION_OR_ESCAPED_SCRIPT"

    string_literals = re.findall(r'"([^"\n]*)"|\'([^\'\n]*)\'', formula)
    if any(CALLS_RE.search(left or right) for left, right in string_literals):
        return None, "RAW_STRING_TEMPLATE_OR_HIDDEN_FIELDS"
    if formula.lstrip().startswith(("\"", "'")):
        return None, "STRING_VALUE_NOT_ALPHA"
    if re.search(r"[㐀-鿿]", formula):
        return None, "UNBOUND_CONCEPT_OR_PROSE"

    placeholders = re.findall(r"\{([^{}]+)\}|<([A-Za-z_][\w ]*)/?\s*>", formula)
    if len({(left or right).strip().lower() for left, right in placeholders}) > 1:
        return None, "MULTIPLE_ABSTRACT_FIELDS"
    for left, right in placeholders:
        slot = (left or right).strip().lower()
        if slot not in FIELD_SLOTS:
            return None, "UNBOUND_ABSTRACT_SLOT:" + slot

    formula = re.sub(r"\{([^{}]+)\}|<([A-Za-z_][\w ]*)/?\s*>", "audit_field", formula)
    if "{" in formula or "}" in formula:
        return None, "UNBOUND_SLOT_OR_SYNTAX"

    stripped = re.sub(r'"[^"\n]*"|\'[^\'\n]*\'', "", formula)
    identifiers = set(re.findall(r"\b[A-Za-z_]\w*\b", stripped))
    keywords = set(re.findall(r"\b([A-Za-z_]\w*)\s*=(?!=)", stripped))
    fields = identifiers - set(calls) - GROUPS - keywords - {"true", "false", "True", "False", "NaN", "nan"}
    if len(fields) != 1:
        return None, "MULTIPLE_FIELDS_OR_UNBOUND_PARAMETERS:" + ",".join(sorted(fields))
    field = next(iter(fields))
    if field in fragment.get("local_names", []):
        return None, "DEPENDENT_LOCAL_VARIABLE"

    recognized = (field == "audit_field" or field.lower() in FIELD_SLOTS | KNOWN_BASE_FIELDS
                  or bool(FIELD_FAMILY_RE.match(field)))
    if not recognized:
        return None, "UNRESOLVED_IDENTIFIER:" + field
    formula = re.sub(r"\b" + re.escape(field) + r"\b", "audit_field", formula)

    function_count, total = count_calls(formula)
    if total >= 6:
        return None, "TOTAL_OPERATOR_COUNT_GE_6"
    if formula.count("(") != formula.count(")"):
        return None, "SYNTAX_UNBALANCED"
    if re.match(r"^\s*-?\s*(?:bucket|densify|group_cartesian_product)\s*\(", formula):
        return None, "GROUP_OUTPUT_NOT_ALPHA_SIGNAL"

    result = verify_fn(formula)
    if not result.get("valid"):
        return None, "LOCAL_VALIDATOR:" + " | ".join(str(x) for x in result.get("errors", []))
    parameter_issue = strict_parameter_check(result.get("ast"))
    if parameter_issue:
        return None, "LOCAL_PARAMETER_DOMAIN:" + parameter_issue

    forbidden_binop = _forbidden_binop_op(result.get("ast"))
    if forbidden_binop:
        return None, "FORBIDDEN_BINARY_SYMBOL:" + forbidden_binop

    if re.search(r"audit_field\s*[-/]\s*audit_field\b", formula) or \
            re.search(r"ts_(?:corr|covariance)\(\s*audit_field\s*,\s*audit_field\s*,", formula):
        return None, "TRIVIAL_SELF_COMPARISON"

    skeleton = canonical_skeleton(formula)
    ast = result.get("ast")
    payload = {
        "formula": formula,
        "canonical_formula_skeleton": skeleton,
        "skeleton_sha256": skeleton_hash(skeleton),
        "function_count": function_count,
        "total_operator_count": total,
        "field": field,
        "field_family": field_family(field),
        "nesting_depth": _ast_depth(ast) if ast is not None else formula.count("("),
        "calls": sorted(set(calls)),
    }
    return payload, None
