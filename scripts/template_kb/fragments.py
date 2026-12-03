# -*- coding: utf-8 -*-
"""片段抽取（自 legacy forum_template_audit.extract_fragments 移植，行为对齐）。

识别围栏代码块、inline 代码、普通/引用行、JSON 字符串值中的完整顶层语句；
不从被排除的复杂式里采摘嵌套子式。纯标准库，不依赖 legacy_core。
"""
from __future__ import annotations

import json
import re

try:
    from .kb import CALLS_RE
except ImportError:  # pragma: no cover
    from kb import CALLS_RE


def _statements(text: str):
    """只切完整顶层语句（括号/引号配平），按 ; 或换行切分。"""
    start, depth, quoted, escape = 0, 0, None, False
    for index, char in enumerate(text):
        if quoted:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == quoted:
                quoted = None
        elif char in "\"'":
            quoted = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        elif char in ";\n" and depth == 0:
            yield text[start:index], start
            start = index + 1
    yield text[start:], start


def extract_fragments(text: str) -> list[dict]:
    """全文件扫描围栏、inline、引用/普通行、JSON 字符串；保留完整语句。"""
    fragments, occupied = [], []
    # 无围栏代码可能跨行赋值；宁可保守拒绝本帖定义过的变量，不漏掉隐藏依赖。
    post_local_names = set(re.findall(r"(?:^|[;\n])\s*(?:>\s*)?([A-Za-z_]\w*)\s*=(?!=)", text))

    def emit(content: str, offset: int, form: str) -> None:
        local_names = post_local_names | set(
            re.findall(r"(?:^|[;\n])\s*([A-Za-z_]\w*)\s*=(?!=)", content)
        )
        for statement, relative in _statements(content):
            if CALLS_RE.search(statement):
                fragments.append(
                    {
                        "raw_expression": statement.strip(),
                        "offset": offset if form == "JSON_STRING" else offset + relative,
                        "format": form,
                        "local_names": sorted(local_names),
                    }
                )

    for match in re.finditer(r"```[^\n]*\n(.*?)```", text, re.S):
        occupied.append(match.span())
        emit(match[1], match.start(1), "FENCED")
    for match in re.finditer(r"(?<!`)`([^`\n]+)`(?!`)", text):
        if not any(a <= match.start() < b for a, b in occupied):
            emit(match[1], match.start(1), "INLINE")
            occupied.append(match.span())
    offset = 0
    for line in text.splitlines(keepends=True):
        if not any(a <= offset < b for a, b in occupied):
            emit(line, offset, "QUOTE_LINE" if line.lstrip().startswith(">") else "PLAIN_LINE")
        offset += len(line)

    # 解析 JSON 字符串值，含嵌套对象里的 template。独立扫描，不依赖围栏语言标签。
    decoder = json.JSONDecoder()
    json_seen = set()

    def walk(value, anchor):
        if isinstance(value, str):
            if CALLS_RE.search(value):
                encoded = json.dumps(value, ensure_ascii=False)
                found = text.find(encoded, anchor)
                emit(value, found if found >= 0 else anchor, "JSON_STRING")
        elif isinstance(value, dict):
            for child in value.values():
                walk(child, anchor)
        elif isinstance(value, list):
            for child in value:
                walk(child, anchor)

    for match in re.finditer(r"[\[{]", text):
        if match.start() in json_seen:
            continue
        try:
            value, length = decoder.raw_decode(text[match.start():])
        except (ValueError, json.JSONDecodeError):
            continue
        if isinstance(value, (dict, list)):
            json_seen.update(range(match.start(), match.start() + length))
            walk(value, match.start())

    # 同一帖同一文本/行只记一次。
    unique = {}
    for row in fragments:
        row["line"] = text[:row.pop("offset")].count("\n") + 1
        key = (row["line"], row["raw_expression"])
        unique.setdefault(key, row)
    return list(unique.values())


def count_calls(formula: str) -> tuple[int, int]:
    """返回 (函数调用数, 含符号的总算子计数)，字符串字面量先剔除。"""
    without_strings = re.sub(r'"[^"\n]*"|\'[^\'\n]*\'', '"STRING"', formula)
    function_count = len(CALLS_RE.findall(without_strings))
    symbols = len(re.findall(r">=|<=|==|!=|&&|\|\||[+\-*/<>]", without_strings))
    return function_count, function_count + symbols
