# -*- coding: utf-8 -*-
"""WQB 本地知识库公共模块：路径、Markdown 代码保护型切块、QA 校验、原文反查。

三处共用：
  - atomize.py / ingest_forum.py   （论坛帖 LLM 原子化）
  - ingest_official.py             （官方准则 + 管理员帖切块）
  - build_index.py / server.py     （LanceDB 建库与 MCP 检索）
"""
from __future__ import annotations

import atexit
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Iterable

WS = Path(__file__).resolve().parents[2]
QA_DIR = WS / "data" / "forum_kb" / "qa"
OFFICIAL_DIR = WS / "data" / "forum_kb" / "official"
DB_DIR = WS / "data" / "forum_kb" / "lancedb_data"
STATE_PATH = WS / "data" / "forum_kb" / "ingest_state.json"

REFERENCE_FORUM = WS / "reference" / "forum"
TOP100_DIR = REFERENCE_FORUM / "top100_2026Q4"
ADMIN_DIR = REFERENCE_FORUM / "admin_posts"
# staging 插件快照渲染出的帖子原文（gitignore 运行期产物）：论坛表 11k+ 篇 QA
# 的原文都在这里；import_webdatascope 会跳过已在 reference 里的条目，两边 post_id 互斥。
STAGING_POSTS_DIR = WS / "staging" / "forum_import" / "posts" / "regular"
OFFICIAL_GUIDES_DIR = WS / "docs" / "official_guides"
LOG_DIR = WS / "logs"


# ---------------------------------------------------------------- 双写日志（终端 + 文件）
class _TeeWriter:
    """stdout/stderr 双写：原样透传终端，同时落盘日志；flush 同步两路。"""

    def __init__(self, original: object, log_file) -> None:
        self._original = original
        self._file = log_file

    def write(self, text: str) -> int:
        if text:
            self._original.write(text)
            self._file.write(text)
        return len(text) if text else 0

    def flush(self) -> None:
        self._original.flush()
        self._file.flush()

    def isatty(self) -> bool:
        return getattr(self._original, "isatty", lambda: False)()

    def __getattr__(self, name: str):
        return getattr(self._original, name)


def setup_file_tee(stem: str, log_dir: Path | None = None) -> Path:
    """把当前进程 stdout/stderr 双写到 ``logs/<stem>_<时间戳>.log``。

    - 终端输出完全不变；日志 UTF-8、行缓冲；
    - 重复调用安全：第二次只换挂日志文件，不重复包装原流；
    - 进程退出时自动 flush。返回日志文件路径。
    """
    log_dir = Path(log_dir) if log_dir else LOG_DIR
    log_dir.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    log_path = log_dir / f"{stem}_{ts}.log"
    f = log_path.open("a", encoding="utf-8", errors="replace", buffering=1)

    def _swap(attr: str) -> None:
        stream = getattr(sys, attr)
        if isinstance(stream, _TeeWriter):
            old = stream._file
            stream._file = f
            if old is not f and not old.closed:
                old.close()
        else:
            setattr(sys, attr, _TeeWriter(stream, f))

    def _close() -> None:
        if not f.closed:
            f.flush()
            f.close()

    _swap("stdout")
    _swap("stderr")
    atexit.register(_close)
    return log_path

MODEL_NAME = "BAAI/bge-small-zh-v1.5"
MODEL_DIR = WS / "data" / "forum_kb" / "model" / MODEL_NAME.split("/")[-1]
QUERY_INSTRUCTION = "为这个句子生成表示以用于检索相关文章："
OFFICIAL_TABLE = "wqb_official_guides"
FORUM_TABLE = "wqb_forum_experiences"

# admin_post 单块字符上限：超过即视为不可拆超巨块（单行代码/序列化 blob），
# 进库后向量会被 512 token 窗口截断成噪声，整块丢弃；源 md 保留在磁盘不删。
ADMIN_CHUNK_CHAR_CEILING = 4000


def resolve_model_path() -> str:
    """本地模型目录优先（彻底离线，不向 hub 发联网 HEAD/processor 探测）；
    缺失时回退 HF repo id（首次需联网下载，走 HF_ENDPOINT 镜像）。"""
    if MODEL_DIR.is_dir() and (MODEL_DIR / "config.json").exists():
        return str(MODEL_DIR)
    return MODEL_NAME


_embedding_model = None


def get_embedding_model():
    """进程级 BGE 单例（懒加载、纯离线、静默）。

    唯一真源：forum_kb（server.py）与 template_kb（embedding.py）都经本函数
    取模型，同一进程只加载一份权重（实测省 ~100MB）。首次调用才导入重型库，
    MCP 进程启动阶段不触碰 torch / sentence_transformers。
    """
    global _embedding_model
    if _embedding_model is None:
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
        os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        import warnings

        warnings.filterwarnings("ignore")
        from sentence_transformers import SentenceTransformer

        _embedding_model = SentenceTransformer(resolve_model_path())
    return _embedding_model

POST_ID_RE = re.compile(r"posts/(\d+)")
TRAILING_ID_RE = re.compile(r"_(\d{8,})\.md$")


# ---------------------------------------------------------------- 路径与元数据
def article_id_from_path(p: Path) -> str:
    """从 `R004_ES81271_标题_42184733027991.md` 提取帖子 ID。"""
    m = TRAILING_ID_RE.search(p.name)
    if m:
        return m.group(1)
    m = POST_ID_RE.search(p.read_text(encoding="utf-8", errors="replace")[:2000])
    if m:
        return m.group(1)
    raise ValueError(f"无法从文件名解析帖子 ID: {p}")


def extract_meta(md_text: str) -> tuple[str, str, str]:
    """返回 (标题, 作者, 点赞)。"""
    title = author = votes = ""
    m = re.search(r"^# (.+)$", md_text, re.M)
    if m:
        title = m.group(1).strip()
    m = re.search(r"\*\*作者\*\*:\s*(.+)", md_text)
    if m:
        author = m.group(1).strip()
    m = re.search(r"得票:\s*(\d+)", md_text)
    if m:
        votes = m.group(1)
    return title, author, votes


_original_index: dict[str, Path] | None = None
_original_index_sig: tuple | None = None


def _original_dirs() -> tuple[Path, ...]:
    """原文反查目录，按优先级排列：reference 受控语料在前，staging 快照在后。"""
    return (TOP100_DIR, ADMIN_DIR, STAGING_POSTS_DIR)


def _original_index_signature() -> tuple:
    """目录签名（路径 + mtime）：目录被替换或增删文件时触发索引重建。"""
    sig: list[tuple] = []
    for base in _original_dirs():
        try:
            mtimes = [base.stat().st_mtime_ns]
        except OSError:
            sig.append((str(base), None))
            continue
        if base == ADMIN_DIR:
            # admin_posts 按作者分目录：子目录增删文件不改父目录 mtime，一并纳入。
            try:
                mtimes.extend(
                    sub.stat().st_mtime_ns for sub in base.iterdir() if sub.is_dir()
                )
            except OSError:
                pass
        sig.append((str(base), tuple(mtimes)))
    return tuple(sig)


def _post_id_from_filename(name: str) -> str:
    """文件名 `{slug}_{post_id}.md` 的尾段即帖子 ID；无下划线返回空串。"""
    stem = name[:-3] if name.endswith(".md") else name
    idx = stem.rfind("_")
    return stem[idx + 1:] if idx >= 0 else ""


def _build_original_index() -> dict[str, Path]:
    index: dict[str, Path] = {}
    for base in _original_dirs():
        if not base.exists():
            continue
        iterator = base.rglob("*.md") if base == ADMIN_DIR else base.glob("*.md")
        for p in iterator:
            pid = _post_id_from_filename(p.name)
            if pid:
                index.setdefault(pid, p)  # 先到先得：reference 优先于 staging
    return index


def find_original_md(post_id: str) -> Path | None:
    """全文反查：按帖子 ID 在 reference 受控语料与 staging 快照里找原始 Markdown。

    索引按目录签名缓存（约 11k 文件建一次 ~80ms，之后 O(1) 查找）；目录被替换或
    增删文件时签名变化自动重建，保证新入库帖子立即可反查。旧实现只扫 reference
    两个目录（且 admin_posts 只做平铺 glob），导致 staging 的 11k+ 篇原文全部反查失败。
    """
    global _original_index, _original_index_sig
    sig = _original_index_signature()
    if _original_index is None or _original_index_sig != sig:
        _original_index = _build_original_index()
        _original_index_sig = sig
    return _original_index.get(post_id)


# ---------------------------------------------------------------- 切块
_FENCE_RE = re.compile(r"^\s*(```|~~~)\s*([^\s`~]*)")
_LIST_PREFIX_RE = re.compile(r"^\s*(?:[-*+>]\s|\d+\.\s|#{1,6}\s)")
_CODE_HEADER_RE = re.compile(
    r"^(?:class|def|if|elif|else|for|while|with|try|except|finally|return|import|from)\b"
)


def _indent_spaces(line: str) -> int:
    m = re.match(r"^[ ]+", line)
    return len(m.group(0)) if m else 0


def _is_indent_code_line(line: str) -> bool:
    """Markdown 缩进代码行：行首 ≥4 空格，且不是列表/引用/标题前缀。"""
    if not line.strip():
        return False
    if _LIST_PREFIX_RE.match(line):
        return False
    return _indent_spaces(line) >= 4


def _is_code_header(line: str) -> bool:
    """顶格的 Python 头行（class/def/if/...），下一行通常跟随缩进体。"""
    return bool(_CODE_HEADER_RE.match(line.strip()))


def _iter_code_segments(text: str) -> list[dict]:
    """把块拆成 text / code 段，保留围栏类型与语言标记。

    返回元素：
      {"type": "text", "lines": [...]}
      {"type": "code", "lang": str, "fence": "```"|"~~~"|""(缩进代码), "lines": [...]}

    - 围栏代码：未闭合围栏的残余行也收进 code 段，避免被当正文腰斩；
    - 缩进代码：连续 ≥2 行缩进行聚成一簇，簇内空行不打散，紧跟的顶格
      class/def 头行一并并入；fence 留空表示原样保留缩进、不补围栏。
    """
    lines = text.split("\n")
    n = len(lines)
    segments: list[dict] = []
    text_buf: list[str] = []
    in_fence = False
    fence = ""
    lang = ""
    fence_buf: list[str] = []
    i = 0

    def flush_text() -> None:
        nonlocal text_buf
        if text_buf:
            segments.append({"type": "text", "lines": text_buf})
            text_buf = []

    while i < n:
        line = lines[i]
        m = _FENCE_RE.match(line)
        if m and (not in_fence or m.group(1) == fence):
            if not in_fence:
                flush_text()
                in_fence, fence, lang = True, m.group(1), m.group(2).strip()
                fence_buf = []
            else:
                segments.append(
                    {"type": "code", "lang": lang, "fence": fence, "lines": fence_buf}
                )
                in_fence, fence, lang, fence_buf = False, "", "", []
            i += 1
            continue
        if in_fence:
            fence_buf.append(line)
            i += 1
            continue

        if _is_indent_code_line(line):
            flush_text()
            cluster = [line]
            i += 1
            while i < n:
                ln = lines[i]
                if _is_indent_code_line(ln):
                    cluster.append(ln)
                    i += 1
                elif ln.strip() == "":
                    # 簇内空行：下一仍是缩进行才保留在簇内，否则结束。
                    if i + 1 < n and _is_indent_code_line(lines[i + 1]):
                        cluster.append(ln)
                        i += 1
                    else:
                        break
                elif _is_code_header(ln) and i + 1 < n and _is_indent_code_line(lines[i + 1]):
                    cluster.append(ln)
                    i += 1
                else:
                    break
            segments.append({"type": "code", "lang": "", "fence": "", "lines": cluster})
            continue

        text_buf.append(line)
        i += 1

    if in_fence:
        segments.append({"type": "code", "lang": lang, "fence": fence, "lines": fence_buf})
    elif text_buf:
        segments.append({"type": "text", "lines": text_buf})
    return segments


def _wrap_code(lang: str, fence: str, lines: list[str]) -> str:
    if not fence:
        # 缩进代码：原样保留缩进，不补围栏。
        return "\n".join(lines)
    open_fence = fence + lang if lang else fence
    return "\n".join([open_fence, *lines, fence])


def _pack_segments(segments: list[dict], max_chars: int) -> list[str]:
    """贪心打包：文本按行边界累积；代码段整体优先，超长则按行拆并逐段包裹围栏。

    行是最小不可分割单位——绝不把一行表达式劈到两个块里。
    """
    out: list[str] = []
    text_buf: list[str] = []
    unit = int(max_chars * 1.4)

    def flush_text() -> None:
        if text_buf:
            out.append("\n".join(text_buf).strip())
            text_buf.clear()

    for seg in segments:
        if seg["type"] == "text":
            for line in seg["lines"]:
                text_buf.append(line)
                if len("\n".join(text_buf)) > unit:
                    flush_text()
            continue
        flush_text()
        code_lines = seg["lines"]
        wrapped = _wrap_code(seg["lang"], seg["fence"], code_lines)
        if len(wrapped) <= max_chars * 2:
            out.append(wrapped)
            continue
        # 代码块本身超长：按整行分组，每组独立包裹成合法代码块。
        group: list[str] = []
        group_len = 0
        for line in code_lines:
            group.append(line)
            group_len += len(line) + 1
            if group_len >= unit:
                out.append(_wrap_code(seg["lang"], seg["fence"], group))
                group, group_len = [], 0
        if group:
            out.append(_wrap_code(seg["lang"], seg["fence"], group))
    flush_text()
    return [c for c in out if c.strip()]


def split_markdown_safely(text: str, max_chars: int = 1100, min_chars: int = 180) -> list[str]:
    """代码保护型 Markdown 切块。

    - 严禁在 ``` / ~~~ 代码块内部切分；
    - 优先在二/三级标题处切；超长时只在代码块外的空行/段落处平滑截断；
    - 过短块向前合并，避免碎片。
    """
    text = (text or "").replace("\r\n", "\n").replace("\xa0", " ")
    blocks: list[str] = []
    cur: list[str] = []
    in_code = False
    in_indent = False
    fence = ""

    def flush() -> None:
        nonlocal cur
        chunk = "\n".join(cur).strip()
        if chunk:
            blocks.append(chunk)
        cur = []

    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            mark = stripped[:3]
            if not in_code:
                in_code, fence = True, mark
                in_indent = False
            elif mark == fence:
                in_code, fence = False, ""
            cur.append(line)
            continue
        if not in_code:
            if _is_indent_code_line(line):
                in_indent = True
            elif stripped != "":
                in_indent = False
        is_heading = bool(re.match(r"^#{2,3}\s", stripped))
        if is_heading and not in_code and not in_indent and cur and len("\n".join(cur)) >= max_chars * 0.9:
            flush()
            cur.append(line)
            continue
        cur.append(line)
        if (not in_code and not in_indent) and len("\n".join(cur)) > max_chars and not stripped:
            flush()

    flush()

    # 合并过短块
    merged: list[str] = []
    for b in blocks:
        if merged and len(b) < min_chars and not b.lstrip().startswith("#"):
            merged[-1] = merged[-1] + "\n\n" + b
        else:
            merged.append(b)

    # 仍超长的块：先按围栏解析成 text/code 段，代码段整体优先、超长按行拆分并
    # 逐段重新包裹围栏；文本按行边界落块。行是最小单位，不切进行内。
    out: list[str] = []
    for b in merged:
        if len(b) <= max_chars * 2:
            out.append(b)
            continue
        out.extend(_pack_segments(_iter_code_segments(b), max_chars))
    return [c for c in out if c.strip()]


def chunk_official_doc(path: Path, rel: str) -> list[dict]:
    """官方准则文档 → 带来源头的块。"""
    text = path.read_text(encoding="utf-8", errors="replace")
    rows = []
    for i, chunk in enumerate(split_markdown_safely(text)):
        head = _nearest_heading(text, chunk)
        rows.append(
            {
                "doc_id": f"doc:{path.stem}:{i}",
                "post_id": "",
                "kind": "official_doc",
                "title": path.stem,
                "source": rel,
                "text": f"[官方准则] {rel} 章节:{head}\n{chunk}",
            }
        )
    return rows


def chunk_admin_post(path: Path, rel: str, max_chunks: int = 10) -> list[dict]:
    """管理员原创帖 → 带 posts/{id} 头的块（保留 back-reference 锚点）。

    管理员帖普遍很长（日记/课程作业合辑可达 1MB+），只取前 max_chunks 块，避免
    单帖稀释官方层检索精度。
    """
    text = path.read_text(encoding="utf-8", errors="replace")
    post_id = article_id_from_path(path)
    title, author, votes = extract_meta(text)
    header = f"posts/{post_id} 标题:{title} 作者:{author} 点赞:{votes} 类型:管理员原创帖"
    chunks = split_markdown_safely(text)
    # 仅 admin_post 路径：丢弃超上限的不可拆巨块；official_doc 切块逻辑不受影响。
    chunks = [c for c in chunks if len(c) <= ADMIN_CHUNK_CHAR_CEILING]
    if len(chunks) > max_chunks:
        chunks = chunks[:max_chunks] + ["（原文过长，以上为前 %d 块，完整原文见 %s）" % (max_chunks, rel)]
    rows = []
    for i, chunk in enumerate(chunks):
        rows.append(
            {
                "doc_id": f"post:{post_id}:{i}",
                "post_id": post_id,
                "kind": "admin_post",
                "title": title,
                "source": rel,
                "text": header + "\n" + chunk,
            }
        )
    return rows


def _nearest_heading(full_text: str, chunk: str) -> str:
    idx = full_text.find(chunk.strip()[:60]) if chunk.strip() else -1
    if idx < 0:
        return ""
    heads = re.findall(r"^#{1,3}\s+(.+)$", full_text[:idx], re.M)
    return heads[-1].strip() if heads else ""


# ---------------------------------------------------------------- QA 校验与加载
def validate_qa_text(text: str, post_id: str) -> tuple[bool, str]:
    """校验原子化产出是否可用（检索端格式：posts/{id} 头 + 成对 Q:/A:）。"""
    if not text:
        return False, "empty"
    if f"posts/{post_id}" not in text:
        return False, "missing_header"
    q = len(re.findall(r"^Q[:：]", text, re.M))
    a = len(re.findall(r"^A[:：]", text, re.M))
    if q < 3:
        return False, f"too_few_qa(q={q})"
    if a < q:
        return False, f"unpaired_qa(q={q},a={a})"
    return True, "ok"


def sanitize_qa(text: str, post_id: str) -> str:
    """去掉模型偶发的代码围栏/多余前言，并保证首行为 posts/{id} 头。"""
    s = (text or "").strip()
    s = re.sub(r"^```[a-zA-Z]*\n", "", s)
    s = re.sub(r"\n```$", "", s).strip()
    lines = s.split("\n")
    for i, ln in enumerate(lines):
        if ln.strip().startswith(f"posts/{post_id}"):
            return "\n".join(lines[i:]).strip()
    for i, ln in enumerate(lines):
        if ln.strip().startswith("posts/"):
            lines[i] = re.sub(r"^posts/\S+", f"posts/{post_id}", ln.strip())
            return "\n".join(lines[i:]).strip()
    return s


def load_qa_docs(qa_dir: Path | None = None) -> list[dict]:
    """读取全部可用 QA 文件 → 论坛经验表行。"""
    qa_dir = Path(qa_dir or QA_DIR)
    rows: list[dict] = []
    for p in sorted(qa_dir.glob("*.qa.md")):
        text = p.read_text(encoding="utf-8", errors="replace")
        m = POST_ID_RE.search(text)
        post_id = m.group(1) if m else p.stem.split(".")[0]
        ok, why = validate_qa_text(text, post_id)
        if not ok:
            continue
        title, author, votes = extract_meta(text)
        rows.append(
            {
                "doc_id": f"post:{post_id}",
                "post_id": post_id,
                "kind": "forum_qa",
                "title": title,
                "source": f"data/forum_kb/qa/{p.name}",
                "text": text,
            }
        )
    return rows


def row_text_header(row: dict) -> str:
    """从 QA 文本里取出 `posts/{id} ...` 头部，用于拼检索结果。"""
    first = (row.get("text") or "").split("\n", 1)[0]
    return first


# ---------------------------------------------------------------- 状态与输出
def load_state() -> dict:
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"done": [], "failed": {}, "started_at": ""}


def save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(STATE_PATH)


def iter_post_files(posts_dir: Path) -> Iterable[Path]:
    return sorted(p for p in Path(posts_dir).glob("*.md") if p.is_file())
