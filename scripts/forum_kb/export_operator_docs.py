# -*- coding: utf-8 -*-
"""把离线算子目录 `operator-reference.json` 导出为可切块入库的 Markdown。

背景：`ingest_official.py` 只读 `*.md`，而 167 个算子的结构化语义（签名、输入/输出类型、
坑位、合法/非法示例、平台实测案例）只存在于同目录的 `operator-reference.json`，此前完全
没有进入 `wqb_official_guides` 表，导致「算子语义 / 输入类型 / 某某算子能否吃事件字段」
一类问题在 official 侧查不到。

产物（默认写入 docs/official_guides/operators/）：
  - <算子名>.md        单算子一页，含签名、类型、语义、示例、实测案例
  - BRAIN_OPERATOR_INDEX.md  按类别分组的算子总索引

用法:
  python scripts/forum_kb/export_operator_docs.py
  python scripts/forum_kb/export_operator_docs.py --out docs/official_guides/operators

入库（不写 docs/official_guides 根目录，走 --extra-dir，kind 仍为 official_doc）:
  python scripts/forum_kb/ingest_official.py \
      --extra-dir docs/official_guides/operators \
      --extra-dir staging/forum_import/articles
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

try:  # 兼容两种导入方式
    from .kb_common import OFFICIAL_GUIDES_DIR, WS
except ImportError:  # pragma: no cover
    from kb_common import OFFICIAL_GUIDES_DIR, WS

SRC_JSON = OFFICIAL_GUIDES_DIR / "wqapi_hualabtech" / "operator-reference.json"
DEFAULT_OUT = OFFICIAL_GUIDES_DIR / "operators"

_VEC_HINT = (
    "不接受 VECTOR / 事件型字段，需先用 vec_* 聚合算子（如 vec_avg、vec_sum）转成 MATRIX 再传入"
)
_MATRIX_HINT = "接受多个取值（VECTOR / 事件型）字段，输出单一 MATRIX 值"


def type_constraint(op: dict) -> str:
    ins = op.get("input_types") or []
    if "VECTOR" in ins:
        return _MATRIX_HINT
    if ins:
        return "输入类型限定为 " + " + ".join(ins) + "；" + _VEC_HINT
    return ""


def sig_lines(op: dict) -> list[str]:
    out = []
    for cf in op.get("call_forms") or []:
        sig = cf.get("signature") or ""
        verdict = cf.get("verdict") or ""
        params = cf.get("parameters") or []
        desc = "，".join(
            f"{p.get('name')}:{p.get('value_type')}{'(必填)' if p.get('required') else '(可选)'}"
            for p in params
        )
        out.append(f"- `{sig}`  — {verdict}" + (f"（参数 {desc}）" if desc else ""))
    return out


def cases_block(op: dict, limit: int = 3) -> list[str]:
    rows = []
    for c in (op.get("cases") or [])[:limit]:
        exp = (c.get("expression") or "").replace("\n", " ")
        verdict = c.get("verdict") or ""
        err = (c.get("result") or {}).get("error_message") or ""
        route = c.get("route") or {}
        r = "/".join(str(route.get(k, "")) for k in ("region", "delay", "universe") if route.get(k))
        line = f"- `{exp}` → {verdict}" + (f"（{r}）" if r else "")
        if err:
            line += f"，平台报错：{err[:160]}"
        rows.append(line)
    return rows


def render(op: dict) -> str:
    cat = (op.get("catalog") or {}).get("category") or "未分类"
    level = (op.get("catalog") or {}).get("level") or ""
    scope = " / ".join((op.get("catalog") or {}).get("scope") or [])
    ins = ", ".join(op.get("input_types") or []) or "-"
    outs = op.get("output_type") or "-"
    lines = [f"# {op['name']} — {cat} 类算子", ""]
    meta = [f"- 类别：{cat}", f"- 输入 → 输出：{ins} → {outs}"]
    if scope:
        meta.append(f"- 作用域：{scope}" + (f"；等级：{level}" if level else ""))
    meta.append(f"- 状态：{op.get('status', '')}")
    lines += meta + [""]

    lines += ["## 签名", ""]
    sig = sig_lines(op) or ["- （目录中无调用形式记录）"]
    lines += sig + [""]

    if op.get("meaning_zh") or op.get("semantics"):
        lines += ["## 语义", ""]
        if op.get("meaning_zh"):
            lines.append(op["meaning_zh"])
        if op.get("semantics"):
            lines.append(f"数理形式：{op['semantics']}")
        lines.append("")

    tc = type_constraint(op)
    if tc:
        lines += ["## 输入类型约束", "", tc, ""]

    if op.get("caveats"):
        lines += ["## 坑位", ""] + [f"- {c}" for c in op["caveats"]] + [""]

    ex = op.get("examples") or {}
    if ex.get("legal") or ex.get("illegal"):
        lines += ["## 示例", ""]
        if ex.get("legal"):
            lines += ["合法："] + [f"- `{e}`" for e in ex["legal"]] + [""]
        if ex.get("illegal"):
            lines += ["非法："] + [f"- `{e}`" for e in ex["illegal"]] + [""]

    cb = cases_block(op)
    if cb:
        lines += ["## 平台实测案例", ""] + cb + [""]
    return "\n".join(lines)


def build_index(ops: list[dict]) -> str:
    by_cat: dict[str, list[dict]] = defaultdict(list)
    for o in ops:
        by_cat[((o.get("catalog") or {}).get("category") or "未分类")].append(o)
    lines = [
        "# BRAIN 算子总索引（167 个，离线目录导出）",
        "",
        "> 逐条语义见同目录 `<算子名>.md`；来源 `docs/official_guides/wqapi_hualabtech/operator-reference.json`"
        "（catalog 1.15.3，含平台实测案例）。",
        "",
        f"共 {len(ops)} 个算子，分 {len(by_cat)} 个类别。",
        "",
    ]
    for cat in sorted(by_cat, key=lambda c: (-len(by_cat[c]), c)):
        lines += [f"## {cat}（{len(by_cat[cat])}）", "", "| 算子 | 签名 | 输入→输出 | 一句话 |", "| --- | --- | --- | --- |"]
        for o in sorted(by_cat[cat], key=lambda x: x["name"]):
            sig = ((o.get("call_forms") or [{}])[0]).get("signature") or ""
            ins = ",".join(o.get("input_types") or []) or "-"
            outs = o.get("output_type") or "-"
            desc = (o.get("meaning_zh") or "").replace("|", "/")[:40]
            lines.append(f"| `{o['name']}` | `{sig}` | {ins}→{outs} | {desc} |")
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="输出目录，默认 docs/official_guides/operators")
    a = ap.parse_args(argv)

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    src = Path(SRC_JSON)
    if not src.exists():
        print(f"[error] 缺少 {src}", flush=True)
        return 2
    data = json.loads(src.read_text(encoding="utf-8"))
    ops = data.get("operators") or []
    out = Path(a.out) if a.out else DEFAULT_OUT
    if not out.is_absolute():
        out = WS / out
    out.mkdir(parents=True, exist_ok=True)

    n = 0
    for op in ops:
        (out / f"{op['name']}.md").write_text(render(op), encoding="utf-8")
        n += 1
    (out.parent / "BRAIN_OPERATOR_INDEX.md").write_text(build_index(ops), encoding="utf-8")
    print(f"[write] {out} -> {n} operator pages; index -> {out.parent / 'BRAIN_OPERATOR_INDEX.md'}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
