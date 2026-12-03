# -*- coding: utf-8 -*-
"""解耦移植的表达式校验器（自 legacy_core 拷贝，行为对齐）。

对外只暴露：
  - verify(expression) -> {"valid": bool, "errors": list, "ast": ASTNode|None}
  - supported_functions：算子签名字典（白名单构建用）
PLY 解析器惰性构建为单例；缺依赖时 verify 返回 invalid 而不是杀进程。
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from .validator import ExpressionValidator, supported_functions  # noqa: F401

_validator: Optional[ExpressionValidator] = None
_init_error: Optional[Exception] = None


def _get_validator() -> ExpressionValidator:
    global _validator, _init_error
    if _validator is None and _init_error is None:
        try:
            _validator = ExpressionValidator()
        except Exception as exc:  # noqa: BLE001 - 缺 ply 等情况兜底
            _init_error = exc
    if _init_error is not None:
        raise _init_error
    return _validator


def verify(expression: str) -> Dict[str, Any]:
    """单表达式语法/AST 校验，返回与旧 verify_alpha_expression 对齐的结构。"""
    try:
        return _get_validator().check_expression(expression)
    except Exception as exc:  # noqa: BLE001
        return {"valid": False, "errors": [f"校验器不可用: {type(exc).__name__}: {exc}"], "ast": None}
