# -*- coding: utf-8 -*-
"""官方层切块入库：docs/official_guides + reference/forum/admin_posts → official/chunks.jsonl。

官方准则与管理员的原创帖不做 LLM 原子化（原文即权威），只做「代码保护型切块 + 来源头」，
写入后由 build_index.py 建 `wqb_official_guides` 表（BM25 + 向量混合检索）。

用法: python scripts/forum_kb/ingest_official.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

try:  # 兼容两种导入方式
    from .kb_common import (
        ADMIN_DIR,
        OFFICIAL_DIR,
        OFFICIAL_GUIDES_DIR,
        WS,
        chunk_admin_post,
        chunk_official_doc,
        setup_file_tee,
    )
except ImportError:  # pragma: no cover
    from kb_common import (
        ADMIN_DIR,
        OFFICIAL_DIR,
        OFFICIAL_GUIDES_DIR,
        WS,
        chunk_admin_post,
        chunk_official_doc,
        setup_file_tee,
    )

# ---------------------------------------------------------------- 噪音排除
# 仅作用于 --extra-dir 纳入的 Help Center 文章；guides 与 admin_post 不套用。
# 排除的是顾问行政/入职/薪酬/推荐/背调/账号等与因子研究无关的帖子；源 md 不删除，
# 只是不切块进库。`Report an error` 一类排错帖保留（技术报错与并发/登录限制相关）。
NOISE_TOP_CATEGORIES = {
    "Process to become a BRAIN consultant",
    "Getting Started for Consultants",
    "Hall of Fame",
}
NOISE_GENERAL_SUBCATEGORIES = {
    "Compensation",
    "Quarterly payments",
    "Referral Program",
    "Background check to become a consultant",
    "Admin",
    "Account-related",
    "Career Opportunity",
    "Webinars",
    "Research consultant role",
    "Vision",
}
_CATEGORY_RE = re.compile(r"\*\*分类路径\*\*:\s*(.+)")


def _article_category(path: Path) -> tuple[str, str]:
    """从文章头提取 `一级分类 / 二级分类`；无分类路径时返回 ("", "")。"""
    text = path.read_text(encoding="utf-8", errors="replace")
    m = _CATEGORY_RE.search(text)
    if not m:
        return "", ""
    parts = [x.strip() for x in m.group(1).split("/")]
    return parts[0], (parts[1] if len(parts) > 1 else "")


def _is_noise_article(path: Path) -> bool:
    top, sub = _article_category(path)
    if top in NOISE_TOP_CATEGORIES:
        return True
    if top == "General FAQs" and sub in NOISE_GENERAL_SUBCATEGORIES:
        return True
    return False


def _rel_or_fallback(p: Path) -> str:
    """相对仓库根的路径；不在仓库内时回退 `extra/<文件名>`，保证 source 可溯源。"""
    try:
        return p.relative_to(WS).as_posix()
    except ValueError:
        return f"extra/{p.name}"


def build_rows(extra_dirs: list[Path] | None = None) -> list[dict]:
    rows: list[dict] = []
    for p in sorted(OFFICIAL_GUIDES_DIR.glob("*.md")):
        rel = _rel_or_fallback(p)
        got = chunk_official_doc(p, rel)
        print(f"[official_doc] {p.name}: {len(got)} chunks", flush=True)
        rows.extend(got)
    n_admin = 0
    for p in sorted(ADMIN_DIR.rglob("*.md")):
        rel = _rel_or_fallback(p)
        if p.stat().st_size > 300_000:
            print(f"[admin_post] skip huge {p.name} ({p.stat().st_size // 1024}KB)", flush=True)
            continue
        try:
            got = chunk_admin_post(p, rel)
        except Exception as exc:  # noqa: BLE001
            print(f"[admin_post] skip {p.name}: {exc}", flush=True)
            continue
        n_admin += len(got)
        rows.extend(got)
    print(f"[admin_post] {n_admin} chunks from admin_posts", flush=True)

    rows.extend(collect_extra_rows(extra_dirs))
    return rows


def collect_extra_rows(extra_dirs: list[Path] | None) -> list[dict]:
    """额外目录（如 staging/forum_import/articles）按官方文档切块，不做 LLM 原子化。"""
    extra_rows: list[dict] = []
    n_extra = 0
    n_noise = 0
    for extra in extra_dirs or []:
        if not extra.exists():
            print(f"[extra] missing dir skipped: {extra}", flush=True)
            continue
        for p in sorted(extra.glob("*.md")):
            rel = _rel_or_fallback(p)
            if _is_noise_article(p):
                n_noise += 1
                continue
            try:
                got = chunk_official_doc(p, rel)
            except Exception as exc:  # noqa: BLE001
                print(f"[extra] skip {p.name}: {exc}", flush=True)
                continue
            n_extra += len(got)
            extra_rows.extend(got)
    if extra_dirs:
        print(
            f"[extra] {n_extra} chunks from {len(extra_dirs)} extra dir(s); "
            f"{n_noise} noise articles excluded",
            flush=True,
        )
    return extra_rows


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--extra-dir",
        action="append",
        default=None,
        help="额外按官方文档切块的 md 目录（可重复）；不写 docs/official_guides",
    )
    a = ap.parse_args(argv)

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    log_path = setup_file_tee("ingest_official")
    print(f"[log] 终端输出同时落盘: {log_path}", flush=True)
    OFFICIAL_DIR.mkdir(parents=True, exist_ok=True)
    extra_dirs = [
        Path(d) if Path(d).is_absolute() else WS / d for d in (a.extra_dir or [])
    ]
    rows = build_rows(extra_dirs)
    seen: set[str] = set()
    uniq: list[dict] = []
    for r in rows:
        if r["doc_id"] in seen:
            continue
        seen.add(r["doc_id"])
        uniq.append(r)
    out = OFFICIAL_DIR / "chunks.jsonl"
    tmp = out.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        for r in uniq:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    tmp.replace(out)
    by_kind: dict[str, int] = {}
    for r in uniq:
        by_kind[r["kind"]] = by_kind.get(r["kind"], 0) + 1
    print(f"[write] {out} rows={len(uniq)} kinds={by_kind}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
