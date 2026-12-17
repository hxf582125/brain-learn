# -*- coding: utf-8 -*-
"""把 WebDataScope 插件导出的 `WQP_CommunityState_*.json` 转成知识库可入库的 Markdown。

只做本地离线转换：不调 LLM、不联网、不连向量库；产物先落 staging 豁免区，
入库链路直读 staging，命令见 `scripts/forum_kb/README.md` 第 7.1 节。

输入结构（插件 chrome.storage.local 键 `WQP_CommunityState`）：
  - `byCommunity[commId].topics[postId]`：帖子，评论在 `post.comments[commentId]`
  - `byCategory[catId].sections[secId].articles[articleId]`：帮助文章

用法见文件末尾 `main()` 或 `--help`。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Iterable

# 复用 forum_kb 的路径常量与解析契约（extract_meta / article_id_from_path）
FORUM_KB_DIR = Path(__file__).resolve().parents[1] / "forum_kb"
if str(FORUM_KB_DIR) not in sys.path:
    sys.path.insert(0, str(FORUM_KB_DIR))

import kb_common  # noqa: E402  (sys.path 已在上方注入)

WS = kb_common.WS
STAGING_DEFAULT = WS / "staging" / "forum_import"

# 管理员作者名单（默认值；可用 --admin-authors 覆盖）。命中名单 → 管理员帖通道，
# 其余 → 普通论坛帖通道。帮助文章全部进文章目录，不参与论坛 QA 原子化。
ADMIN_AUTHORS: set[str] = {"WL13229", "KH94146"}

HELP_CENTER_BASE = "https://support.worldquantbrain.com"

# 300KB：管理员帖 ingest 侧 >300KB 会跳过（见 kb_common.chunk_admin_post /
# ingest_official.py），导入阶段先打 WARN，归置时人工决策。
HUGE_BYTES = 300_000

UNKNOWN_AUTHOR = "Unknown"
UNKNOWN_DATE = "Unknown Date"
# 主帖正文缺失但有有效评论时的正文占位（问答帖答案在评论里，保留并明确标注）。
EMPTY_BODY_PLACEHOLDER = "（原帖正文缺失，以下为评论内容）"

# Windows 文件非法字符；slug 另按任务契约只保留中英文 / 数字 / 空格 / -_[]【】。
_ILLEGAL_FS_CHARS = re.compile(r'[\\/:*?"<>|]+')
_WS_RE = re.compile(r"\s+")
_MULTI_BLANK_RE = re.compile(r"\n{3,}")
_TRAILING_SPACE_RE = re.compile(r"[ \t]+\n")


# --------------------------------------------------------------------------
# HTML → Markdown（标准库 html.parser，不引入 beautifulsoup4 / Playwright）
# --------------------------------------------------------------------------
# 无闭合子元素的 void 标签：只挂到当前父节点，不压栈，避免连续 <br> 把栈撑到
# 上千层导致递归溢出（论坛代码帖常见大量 <br> 换行）。
VOID_TAGS = {
    "br", "hr", "img", "input", "meta", "link", "col", "source", "wbr",
    "area", "base", "embed", "track", "param",
}


class _Node:
    """轻量 DOM 节点：tag 为 None 表示文本碎片。"""

    __slots__ = ("tag", "attrs", "children", "parent")

    def __init__(self, tag: str | None, attrs: dict[str, str], parent: "_Node | None"):
        self.tag = tag
        self.attrs = attrs
        self.children: list[Any] = []
        self.parent = parent


class _TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node(None, {}, None)
        self.stack: list[_Node] = [self.root]
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self._skip_depth > 0:
            self._skip_depth += 1
            return
        if tag in ("script", "style", "noscript", "template"):
            self._skip_depth = 1
            return
        node = _Node(tag, {k: (v or "") for k, v in attrs}, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        # 自闭合标签（<img .../>、<br/>、<hr/> 等）
        if self._skip_depth > 0:
            return
        node = _Node(tag, {k: (v or "") for k, v in attrs}, self.stack[-1])
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag: str) -> None:
        if self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if not self.stack:
            return
        if self.stack[-1].tag == tag:
            self.stack.pop()
            return
        # 容错：Zendesk 片段偶有未闭合标签，回溯到同名节点再弹栈。
        for idx in range(len(self.stack) - 1, 0, -1):
            if self.stack[idx].tag == tag:
                del self.stack[idx:]
                return

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        self.stack[-1].children.append(("text", data))


def _node_text(node: _Node) -> str:
    """迭代式取纯文本，避免深层嵌套 / 连续 void 标签撑爆递归栈。

    `<br>` 转成换行（代码块内换行可读），`<hr>` 留空行；帧式 DFS 保留原始顺序。
    """
    parts: list[str] = []
    frames: list[list[Any]] = [[node.children, 0]]
    while frames:
        children, idx = frames[-1]
        if idx >= len(children):
            frames.pop()
            continue
        child = children[idx]
        frames[-1][1] += 1
        if isinstance(child, tuple):
            parts.append(child[1])
        elif isinstance(child, _Node) and child.tag == "br":
            parts.append("\n")
        elif isinstance(child, _Node) and child.tag == "hr":
            parts.append("\n\n")
        else:
            frames.append([child.children, 0])
    return "".join(parts)


def _resolve_url(href: str) -> str:
    href = (href or "").strip()
    if not href:
        return ""
    if href.startswith(("http://", "https://", "mailto:", "tel:", "#", "javascript:")):
        return href
    if href.startswith("/"):
        return HELP_CENTER_BASE + href
    return HELP_CENTER_BASE + "/" + href


def _find_code_lang(node: _Node) -> str:
    cls = node.attrs.get("class", "")
    for token in cls.split():
        if token.startswith("language-"):
            return token.split("language-", 1)[1].strip()
    return ""


# 渲染递归深度上限：超过即降级为纯文本，避免畸形 HTML 撑爆 C 栈。
_MAX_RENDER_DEPTH = 200


def _render(node: Any, list_depth: int = 0, depth: int = 0) -> str:
    if isinstance(node, tuple):
        return node[1]
    if depth > _MAX_RENDER_DEPTH:
        return _node_text(node)

    tag = node.tag
    if tag in ("br",):
        return "\n"
    if tag == "hr":
        return "\n\n---\n\n"

    if tag in ("p", "div", "section", "article", "header", "footer", "main", "aside"):
        inner = _render_children(node, depth).strip()
        return f"\n\n{inner}\n\n" if inner else ""

    if tag in ("strong", "b"):
        inner = _render_children(node, depth).strip()
        return f" **{inner}** " if inner else ""
    if tag in ("em", "i"):
        inner = _render_children(node, depth).strip()
        return f" *{inner}* " if inner else ""
    if tag in ("del", "s", "strike"):
        inner = _render_children(node, depth).strip()
        return f" ~~{inner}~~ " if inner else ""

    if tag == "code":
        if node.parent is not None and node.parent.tag == "pre":
            return _node_text(node)
        inner = _node_text(node).strip()
        return f" `{inner}` " if inner else ""

    if tag == "pre":
        code_el = next((c for c in node.children if isinstance(c, _Node) and c.tag == "code"), None)
        code_text = (_node_text(code_el) if code_el else _node_text(node)).rstrip()
        lang = _find_code_lang(code_el) if code_el is not None else ""
        if not code_text.strip():
            return ""
        return f"\n\n```\n{code_text}\n```\n\n" if not lang else f"\n\n```{lang}\n{code_text}\n```\n\n"

    if tag == "a":
        href = _resolve_url(node.attrs.get("href", ""))
        inner = _render_children(node, depth).strip()
        if href and inner:
            return f" [{inner}]({href}) "
        return href or inner

    if tag == "img":
        raw_src = (node.attrs.get("src") or "").strip()
        if not raw_src or raw_src.startswith("data:"):
            return ""  # 第一版不下载图、不内联 base64；仅保留外链
        src = _resolve_url(raw_src)
        alt = (node.attrs.get("alt") or "图片").strip() or "图片"
        return f" ![{alt}]({src}) "

    if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
        level = int(tag[1])
        inner = _render_children(node, depth).strip()
        return f"\n\n{'#' * level} {inner}\n\n" if inner else ""

    if tag == "blockquote":
        inner = _render_children(node, depth).strip()
        if not inner:
            return ""
        lines = [ln.strip() for ln in inner.split("\n") if ln.strip()]
        return "\n" + "\n".join(f"> {ln}" for ln in lines) + "\n"

    if tag == "ul":
        return _render_list(node, ordered=False, depth=list_depth)
    if tag == "ol":
        return _render_list(node, ordered=True, depth=list_depth)

    if tag == "table":
        return _render_table(node)

    if tag in ("input", "button", "select", "textarea", "form", "link", "meta"):
        return ""

    # span / font / sup / sub / 普通容器：原样透传子节点
    return _render_children(node, depth)


def _render_children(node: _Node, depth: int = 0) -> str:
    return "".join(_render(child, depth=depth + 1) for child in node.children)


def _render_list(node: _Node, ordered: bool, depth: int) -> str:
    out: list[str] = []
    idx = 1
    indent = "  " * depth
    for child in node.children:
        if not isinstance(child, _Node) or child.tag != "li":
            continue
        inner = _render_children(child, depth=depth + 1).strip()
        # 嵌套列表（ul/ol）会自带缩进；普通行压成单行
        inner = _WS_RE.sub(" ", inner).strip()
        if not inner:
            continue
        prefix = f"{indent}{idx}. " if ordered else f"{indent}- "
        out.append(prefix + inner)
        idx += 1
    if not out:
        return ""
    return "\n" + "\n".join(out) + "\n"


def _render_table(node: _Node) -> str:
    rows: list[list[str]] = []
    for tr in node.children:
        if not isinstance(tr, _Node) or tr.tag != "tr":
            continue
        cells = [
            _WS_RE.sub(" ", _render_children(cell)).strip()
            for cell in tr.children
            if isinstance(cell, _Node) and cell.tag in ("td", "th")
        ]
        if cells:
            rows.append(cells)
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    lines = ["| " + " | ".join(rows[0]) + " |", "| " + " | ".join("---" for _ in range(width)) + " |"]
    for r in rows[1:]:
        lines.append("| " + " | ".join(r) + " |")
    return "\n\n" + "\n".join(lines) + "\n\n"


def html_to_markdown(html: str | None) -> str:
    """Zendesk HTML 片段 → 清洗后的 Markdown。空输入返回空串。"""
    if not html:
        return ""
    builder = _TreeBuilder()
    try:
        builder.feed(html)
        builder.close()
    except Exception:  # noqa: BLE001 — 片段畸形时退回纯文本，不阻断导入
        return re.sub(r"\s+", " ", html).strip()

    text = "".join(_render(child) for child in builder.root.children)
    text = text.replace("\xa0", " ").replace("\r\n", "\n").replace("\r", "\n")
    text = _TRAILING_SPACE_RE.sub("\n", text)
    text = _MULTI_BLANK_RE.sub("\n\n", text)
    return text.strip()


# --------------------------------------------------------------------------
# 字段容错与文件名
# --------------------------------------------------------------------------
def _clean_str(value: Any, default: str = UNKNOWN_AUTHOR) -> str:
    if value is None:
        return default
    s = str(value).strip()
    return s if s else default


def _clean_votes(value: Any) -> str:
    if value is None or value == "":
        return "0"
    try:
        num = float(value)
        # 头部 `得票: (\d+)` 正则只认非负整数；负净票（少见，如 downvote -1）按 0 展示。
        if num < 0:
            num = 0
        return str(int(num)) if num.is_integer() else str(num)
    except (TypeError, ValueError):
        return "0"


def slugify(title: str | None, fallback_id: str) -> str:
    """标题清洗 slug：保留中英文 / 数字 / 空格 / -_[]【】，剔除 Windows 非法字符。"""
    t = title or ""
    t = _ILLEGAL_FS_CHARS.sub("", t)
    kept = [
        c
        for c in t
        if c.isalnum() or c in (" ", "-", "_", "[", "]", "【", "】")
    ]
    t = "".join(kept)
    t = _WS_RE.sub(" ", t).strip(" -_")
    if not t:
        t = fallback_id
    if len(t) > 80:
        t = t[:80].rstrip(" -_")
    return t


def build_filename(title: str | None, entry_id: str) -> str:
    return f"{slugify(title, entry_id)}_{entry_id}.md"


# --------------------------------------------------------------------------
# 条目收集与渲染
# --------------------------------------------------------------------------
@dataclass
class CollectedPost:
    post: dict[str, Any]
    comments: list[dict[str, Any]]
    community_title: str


@dataclass
class CollectedArticle:
    article: dict[str, Any]
    category_title: str
    section_title: str


def load_state(path: Path) -> dict[str, Any]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, dict) and ("byCommunity" in raw or "byCategory" in raw):
        return raw
    # 兼容外层包了一层 `{state: {...}}` 的导出
    if isinstance(raw, dict) and isinstance(raw.get("state"), dict):
        return raw["state"]
    return {}


def collect_posts(state: dict[str, Any]) -> list[CollectedPost]:
    out: list[CollectedPost] = []
    for comm in (state.get("byCommunity") or {}).values():
        comm_title = str(comm.get("title") or "").strip()
        for post in (comm.get("topics") or {}).values():
            comments = list((post.get("comments") or {}).values())
            out.append(CollectedPost(post=post, comments=comments, community_title=comm_title))
    return out


def collect_articles(state: dict[str, Any]) -> list[CollectedArticle]:
    out: list[CollectedArticle] = []
    for cat in (state.get("byCategory") or {}).values():
        cat_title = str(cat.get("title") or "").strip()
        for sec in (cat.get("sections") or {}).values():
            sec_title = str(sec.get("title") or "").strip()
            for art in (sec.get("articles") or {}).values():
                out.append(CollectedArticle(article=art, category_title=cat_title, section_title=sec_title))
    return out


def render_post_md(post: dict[str, Any], comments: list[dict[str, Any]]) -> str:
    title = _clean_str(post.get("title"), str(post.get("id") or UNKNOWN_AUTHOR))
    author = _clean_str(post.get("author"))
    dt = _clean_str(post.get("datetime"), UNKNOWN_DATE)
    votes = _clean_votes(post.get("voteNum"))
    body = html_to_markdown(post.get("postContent"))

    lines: list[str] = [
        f"# {title}",
        "",
        f"- **链接**: {post.get('url') or ''}",
        f"- **作者**: {author}",
        f"- **发布时间/热度**: {dt}, 得票: {votes}",
        "",
        "## 帖子正文",
        "",
        body or EMPTY_BODY_PLACEHOLDER,
        "",
        "---",
        "",
        f"## 讨论与评论 ({len(comments)})",
        "",
    ]
    for idx, comment in enumerate(comments, 1):
        c_author = _clean_str(comment.get("author"))
        c_time = _clean_str(comment.get("commentTimeDatetime"), UNKNOWN_DATE)
        c_body = html_to_markdown(comment.get("commentContent"))
        lines += [
            f"### 评论 #{idx} (作者: {c_author}, 时间: {c_time})",
            "",
            c_body,
            "",
            "---",
            "",
        ]
    return "\n".join(lines).rstrip() + "\n"


def render_article_md(article: dict[str, Any], category_title: str, section_title: str) -> str:
    title = _clean_str(article.get("title"), str(article.get("id") or UNKNOWN_AUTHOR))
    author = _clean_str(article.get("author"))
    dt = _clean_str(article.get("datetime"), UNKNOWN_DATE)
    votes = _clean_votes(article.get("voteNum"))
    body = html_to_markdown(article.get("articleContent"))
    path_parts = [p for p in (category_title, section_title) if p]

    lines: list[str] = [
        f"# {title}",
        "",
        f"- **链接**: {article.get('url') or ''}",
        f"- **作者**: {author}",
        f"- **发布时间/热度**: {dt}, 得票: {votes}",
    ]
    if path_parts:
        lines.append(f"- **分类路径**: {' / '.join(path_parts)}")
    lines += ["", "## 文章正文", "", body, ""]
    return "\n".join(lines).rstrip() + "\n"


def classify_author(author: str, admin_authors: set[str]) -> str:
    return "admin" if author in admin_authors else "regular"


# --------------------------------------------------------------------------
# 去重 / 自检 / 落盘
# --------------------------------------------------------------------------
def scan_reference() -> tuple[dict[str, str], set[str]]:
    """扫描只读 reference/forum。

    返回:
      - admin_index: 管理员帖 id → 作者目录名（`admin_posts/<作者>/` 子目录）；
      - existing_ids: reference 中已存在的全部条目 id（top100 平铺 + admin 子目录递归）。

    注意：`kb_common.find_original_md` 现为目录索引缓存（admin 子目录走 rglob），
    导入去重仍独立扫描磁盘，不依赖其进程内缓存，避免管理员旧帖在 staging 重复落盘。
    """
    admin_index: dict[str, str] = {}
    existing: set[str] = set()

    if kb_common.TOP100_DIR.exists():
        for p in kb_common.TOP100_DIR.glob("*_*.md"):
            try:
                existing.add(kb_common.article_id_from_path(p))
            except ValueError:
                continue

    if kb_common.ADMIN_DIR.exists():
        for p in kb_common.ADMIN_DIR.rglob("*_*.md"):
            try:
                pid = kb_common.article_id_from_path(p)
            except ValueError:
                continue
            existing.add(pid)
            admin_index[pid] = p.parent.name

    return admin_index, existing


def _existing_in_staging(staging_dir: Path, entry_id: str) -> bool:
    for base in (staging_dir / "posts", staging_dir / "articles"):
        if base.exists():
            if any(base.rglob(f"*_{entry_id}.md")):
                return True
    return False


def already_exists(
    entry_id: str,
    staging_dir: Path,
    reference_ids: set[str],
    force: bool,
) -> bool:
    if force:
        return False
    if entry_id in reference_ids:
        return True
    return _existing_in_staging(staging_dir, entry_id)


def self_check(md_text: str, entry_id: str, path: Path) -> list[str]:
    """产物头部与文件名必须能被 kb_common 解析；返回问题清单（空 = 通过）。"""
    problems: list[str] = []
    title, author, votes = kb_common.extract_meta(md_text)
    if not title:
        problems.append("missing_title")
    if not author:
        problems.append("missing_author")
    if not votes:
        problems.append("missing_votes")
    try:
        parsed_id = kb_common.article_id_from_path(path)
        if parsed_id != str(entry_id):
            problems.append(f"id_mismatch(path={parsed_id}, entry={entry_id})")
    except ValueError as exc:
        problems.append(f"id_parse_failed: {exc}")
    return problems


@dataclass
class ImportResult:
    posts_written: int = 0
    comments_written: int = 0
    articles_written: int = 0
    skipped_empty: list[dict[str, str]] = field(default_factory=list)
    skipped_duplicate: list[dict[str, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    failures: list[dict[str, str]] = field(default_factory=list)
    planned: list[dict[str, str]] = field(default_factory=list)
    unclassified_authors: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "posts_written": self.posts_written,
            "comments_written": self.comments_written,
            "articles_written": self.articles_written,
            "skipped_empty": self.skipped_empty,
            "skipped_duplicate": self.skipped_duplicate,
            "warnings": self.warnings,
            "failures": self.failures,
        }


def _comment_body_present(comment: dict[str, Any]) -> bool:
    return bool((comment.get("commentContent") or "").strip())


def run_import(
    state: dict[str, Any],
    out_dir: Path,
    *,
    only: str = "all",
    limit: int | None = None,
    force: bool = False,
    dry_run: bool = False,
    admin_authors: set[str] | None = None,
) -> ImportResult:
    admin_authors = set(admin_authors or ADMIN_AUTHORS)
    admin_index, reference_ids = scan_reference()
    result = ImportResult()
    written_count = 0

    def under_limit() -> bool:
        return limit is None or written_count < limit

    # ---- 帖子 ----
    if only in ("all", "posts"):
        for item in collect_posts(state):
            if not under_limit():
                break
            post = item.post
            entry_id = str(post.get("id") or "").strip()
            if not entry_id:
                result.skipped_empty.append({"kind": "post", "id": "(no-id)", "reason": "missing_id"})
                continue
            valid_comments = [c for c in item.comments if _comment_body_present(c)]
            skipped_comments = [c for c in item.comments if not _comment_body_present(c)]
            for c in skipped_comments:
                result.skipped_empty.append(
                    {"kind": "comment", "id": str(c.get("id") or ""), "post_id": entry_id, "reason": "empty_comment_body"}
                )

            body = html_to_markdown(post.get("postContent"))
            # 正文缺失但评论有实质内容：不跳过（问答帖的答案在评论里，如 if_else/backfill 建议），
            # render_post_md 会写占位说明；正文与评论都空才 skip。
            if not body and not valid_comments:
                result.skipped_empty.append({"kind": "post", "id": entry_id, "reason": "empty_body"})
                continue

            if already_exists(entry_id, out_dir, reference_ids, force):
                result.skipped_duplicate.append({"kind": "post", "id": entry_id})
                continue

            md_text = render_post_md(post, valid_comments)
            author = _clean_str(post.get("author"))
            # 作者命中名单 → admin；作者缺失但 id 已在 reference 管理员目录中 → 按旧目录回退；
            # 其余归 regular。作者缺失且无法回退的计入未分类，归置前人工复核。
            if author in admin_authors:
                bucket, bucket_author = "admin", author
            elif entry_id in admin_index:
                bucket, bucket_author = "admin", admin_index[entry_id]
            else:
                bucket, bucket_author = "regular", author
                if author == UNKNOWN_AUTHOR:
                    result.unclassified_authors += 1

            if bucket == "admin":
                target_dir = out_dir / "posts" / "admin" / bucket_author
            else:
                target_dir = out_dir / "posts" / "regular"
            filename = build_filename(post.get("title"), entry_id)
            target_path = target_dir / filename

            problems = self_check(md_text, entry_id, target_path)
            if problems:
                result.failures.append({"kind": "post", "id": entry_id, "path": str(target_path), "problems": "; ".join(problems)})
                continue

            size = len(md_text.encode("utf-8"))
            if size > HUGE_BYTES:
                result.warnings.append(f"post {entry_id} 体积 {size // 1024}KB > 300KB，归置到管理员帖通道时 ingest 侧会跳过")

            result.planned.append({"kind": "post", "id": entry_id, "path": str(target_path), "bucket": bucket})
            if not dry_run:
                target_dir.mkdir(parents=True, exist_ok=True)
                target_path.write_text(md_text, encoding="utf-8", newline="\n")
            result.posts_written += 1
            result.comments_written += len(valid_comments)
            written_count += 1

    # ---- 帮助文章 ----
    if only in ("all", "articles"):
        for item in collect_articles(state):
            if not under_limit():
                break
            article = item.article
            entry_id = str(article.get("id") or "").strip()
            if not entry_id:
                result.skipped_empty.append({"kind": "article", "id": "(no-id)", "reason": "missing_id"})
                continue
            body = html_to_markdown(article.get("articleContent"))
            if not body:
                result.skipped_empty.append({"kind": "article", "id": entry_id, "reason": "empty_body"})
                continue

            if already_exists(entry_id, out_dir, reference_ids, force):
                result.skipped_duplicate.append({"kind": "article", "id": entry_id})
                continue

            md_text = render_article_md(article, item.category_title, item.section_title)
            target_dir = out_dir / "articles"
            filename = build_filename(article.get("title"), entry_id)
            target_path = target_dir / filename

            problems = self_check(md_text, entry_id, target_path)
            if problems:
                result.failures.append({"kind": "article", "id": entry_id, "path": str(target_path), "problems": "; ".join(problems)})
                continue

            size = len(md_text.encode("utf-8"))
            if size > HUGE_BYTES:
                result.warnings.append(f"article {entry_id} 体积 {size // 1024}KB > 300KB")

            result.planned.append({"kind": "article", "id": entry_id, "path": str(target_path)})
            if not dry_run:
                target_dir.mkdir(parents=True, exist_ok=True)
                target_path.write_text(md_text, encoding="utf-8", newline="\n")
            result.articles_written += 1
            written_count += 1

    if result.unclassified_authors:
        result.warnings.append(
            f"分类未命中: {result.unclassified_authors} 条帖子作者字段缺失（导出未带作者），"
            "已暂归 regular，归置前需人工复核是否应为管理员帖"
        )

    return result


def _print_summary(result: ImportResult, out_dir: Path, dry_run: bool) -> None:
    print(f"[{'dry-run 计划' if dry_run else '落盘'}] 输出目录: {out_dir}")
    print(f"  帖子: {result.posts_written}（含评论 {result.comments_written} 条）")
    print(f"  文章: {result.articles_written}")
    print(f"  跳过(空正文/无 id): {len(result.skipped_empty)}")
    print(f"  跳过(已存在): {len(result.skipped_duplicate)}")
    print(f"  分类未命中(作者缺失暂归 regular): {result.unclassified_authors}")
    print(f"  WARN: {len(result.warnings)}")
    for w in result.warnings:
        print(f"    - WARN {w}")
    print(f"  自检失败: {len(result.failures)}")
    for f in result.failures:
        print(f"    - FAIL {f['kind']} {f['id']}: {f['problems']}")
    if result.skipped_empty:
        for s in result.skipped_empty:
            print(f"    - SKIP {s['kind']} {s.get('id', '')}: {s['reason']}")


def parse_admin_authors(raw: str | None) -> set[str]:
    if not raw:
        return set(ADMIN_AUTHORS)
    return {a.strip() for a in raw.split(",") if a.strip()}


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="把 WebDataScope 导出的 WQP_CommunityState JSON 转成 staging 区 Markdown（纯离线）。"
    )
    parser.add_argument("--input", required=True, help="WQP_CommunityState_<时间戳>.json 路径")
    parser.add_argument("--out-dir", default=str(STAGING_DEFAULT), help="产物目录，默认 staging/forum_import")
    parser.add_argument("--only", choices=("posts", "articles", "all"), default="all", help="只导出帖子 / 文章 / 全部")
    parser.add_argument("--limit", type=int, default=None, help="最多渲染条目数（按处理顺序）")
    parser.add_argument("--force", action="store_true", help="忽略 reference 与 staging 已有同 id 条目，覆盖重写")
    parser.add_argument("--dry-run", action="store_true", help="只打印计划与自检结果，不落盘")
    parser.add_argument("--admin-authors", default=None, help="逗号分隔的管理员作者名单，覆盖默认名单")
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"[ERROR] 输入文件不存在: {input_path}")
        return 2
    out_dir = Path(args.out_dir)

    try:
        state = load_state(input_path)
    except json.JSONDecodeError as exc:
        print(f"[ERROR] JSON 解析失败: {exc}")
        return 2
    if not state:
        print("[ERROR] JSON 中未找到 byCommunity / byCategory 数据")
        return 2

    result = run_import(
        state,
        out_dir,
        only=args.only,
        limit=args.limit,
        force=args.force,
        dry_run=args.dry_run,
        admin_authors=parse_admin_authors(args.admin_authors),
    )
    _print_summary(result, out_dir, args.dry_run)
    return 0 if not result.failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
