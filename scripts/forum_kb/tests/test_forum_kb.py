# -*- coding: utf-8 -*-
"""scripts/forum_kb 单测：切块 / QA 校验 / 批量计划 / MCP 懒加载与检索装配。

约束：不联网、不加载 torch；LLM 通道用 mock 的 openai 客户端，不发起真实请求。
"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

import atomize
import eval_retrieval
import ingest_forum
import ingest_official
import kb_common as kb
import server

FORUM_KB_DIR = Path(__file__).resolve().parents[1]


# ------------------------------------------------------------------ 切块
def test_split_keeps_code_block_intact() -> None:
    code = "```python\n" + "\n".join(f"x_{i} = ts_rank(close, {i})" for i in range(40)) + "\n```"
    text = "## 第一节\n\n" + ("正文段落。" * 30) + "\n\n" + code + "\n\n## 第二节\n\n" + ("结论。" * 20)
    chunks = kb.split_markdown_safely(text, max_chars=400)
    assert chunks
    joined = "\n\n".join(chunks)
    assert "x_0 = ts_rank(close, 0)" in joined
    assert joined.count("```") % 2 == 0, "代码围栏必须成对，不能被切断"
    assert any("第二节" in c for c in chunks)


def test_split_oversized_code_splits_by_line_with_fences() -> None:
    """超长代码块：按整行分组拆分，每段重新包裹围栏，不劈进行内、不丢行。"""
    code_lines = [
        f"x_{i} = ts_rank(close, {i}) + ts_mean(open, {i})" for i in range(120)
    ]
    code = "```python\n" + "\n".join(code_lines) + "\n```"
    text = "## 标题\n\n正文开头。\n\n" + code + "\n\n结尾段。"
    chunks = kb.split_markdown_safely(text, max_chars=400)
    # 每个块的围栏必须自成对（0 或 2），不允许出现半块围栏
    for c in chunks:
        assert c.count("```") in (0, 2), c[:160]
    # 代码行一条不丢、顺序不变、没有被劈成两行
    recovered = [
        ln
        for c in chunks
        for ln in c.splitlines()
        if ln.strip() and not ln.strip().startswith("```") and ln.startswith("x_")
    ]
    assert recovered == code_lines


def test_split_indent_code_cluster_kept_intact() -> None:
    """缩进裸代码：连续缩进行 + 顶格 class/def 头行聚成一簇，行完整不丢、不劈半。"""
    body = [
        "class SessionManager:",
        "    def __init__(self, session):",
        "        self.session = session",
        "",
        "    def refresh(self):",
        "        with self.lock:",
        "            self.session.close()",
    ]
    text = "## 讨论\n\n正文一段。\n\n" + "\n".join(body) + "\n\n收尾。"
    chunks = kb.split_markdown_safely(text, max_chars=300)
    joined = "\n".join(chunks)
    for ln in body:
        if ln.strip():
            assert ln in joined, ln
    assert "self.session = session" in joined
    assert "self.session.close()" in joined


def test_split_normalizes_nbsp_indentation() -> None:
    """\\xa0 不间断空格缩进归一为普通空格后，仍能被识别为缩进代码行。"""
    body = "def refresh():\n\xa0\xa0\xa0\xa0with self.lock:\n\xa0\xa0\xa0\xa0\xa0\xa0self.session.close()"
    chunks = kb.split_markdown_safely(body, max_chars=300)
    joined = "\n".join(chunks).replace("\xa0", " ")
    assert "self.session.close()" in joined
    assert "with self.lock:" in joined


def test_split_does_not_emit_tiny_fragments() -> None:
    text = "\n\n".join(f"## 小节{i}\n" + "内容行。" * 60 for i in range(6))
    chunks = kb.split_markdown_safely(text, max_chars=500, min_chars=120)
    assert all(len(c) >= 120 for c in chunks), [len(c) for c in chunks]


def test_chunk_admin_post_caps_chunks(tmp_path: Path) -> None:
    src = tmp_path / "R001_A_管理员帖_42184733027991.md"
    src.write_text(
        "# 管理员帖标题\n\n- **作者**: WL13229\n- **发布时间/热度**: 1个月前, 得票: 12\n\n"
        + "\n\n".join(f"## 小节{i}\n" + "正文内容。" * 80 for i in range(8)),
        encoding="utf-8",
    )
    rows = kb.chunk_admin_post(src, "reference/forum/admin_posts/R001_A_管理员帖_42184733027991.md", max_chunks=3)
    assert 1 <= len(rows) <= 4
    assert all("posts/42184733027991" in r["text"] for r in rows)
    assert rows[0]["post_id"] == "42184733027991"


def test_chunk_admin_post_drops_oversized_blob() -> None:
    """单行不可拆 blob（序列化/超长代码行）超上限后整块丢弃，不进库当噪声向量。

    注意：切块器按空行成块，短段落会被并入相邻巨块；混合帖里被并入的短段随之丢弃，
    这是当前切块语义，不为此改成分行/分字符拆分（避免影响其他生成逻辑）。
    """
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        blob = Path(td) / "R002_巨块_42184733027992.md"
        blob.write_text(
            "# 巨块帖\n\n- **作者**: WL13229\n- **发布时间/热度**: 1个月前, 得票: 3\n\n"
            "## 单行序列化\n\n" + "X" * 10_000 + "\n",
            encoding="utf-8",
        )
        rows = kb.chunk_admin_post(blob, "reference/forum/admin_posts/R002_巨块_42184733027992.md")
        assert rows == [], "纯巨块帖应整块丢弃"

        clean = Path(td) / "R003_正常_42184733027993.md"
        clean.write_text(
            "# 正常帖\n\n- **作者**: WL13229\n- **发布时间/热度**: 1个月前, 得票: 3\n\n"
            "## 小节\n\n" + "正文内容。" * 60 + "\n",
            encoding="utf-8",
        )
        kept = kb.chunk_admin_post(clean, "reference/forum/admin_posts/R003_正常_42184733027993.md")
        assert kept, "正常帖不应被误删"
        assert all(len(r["text"]) <= kb.ADMIN_CHUNK_CHAR_CEILING + 200 for r in kept)


def test_ingest_official_flags_noise_articles(tmp_path: Path) -> None:
    """按分类路径排除顾问行政/入职/荣誉类 FAQ；技术排错帖保留。"""
    comp = tmp_path / "Compensation_x_7234302353047.md"
    comp.write_text("# T\n\n- **分类路径**: General FAQs / Compensation\n", encoding="utf-8")
    err = tmp_path / "Error_x_5971935347735.md"
    err.write_text("# T\n\n- **分类路径**: General FAQs / Report an error\n", encoding="utf-8")
    hoam = tmp_path / "HoF_x_33000000000000.md"
    hoam.write_text("# T\n\n- **分类路径**: Hall of Fame / Top\n", encoding="utf-8")
    assert ingest_official._is_noise_article(comp)
    assert not ingest_official._is_noise_article(err)
    assert ingest_official._is_noise_article(hoam)


# ------------------------------------------------------------------ QA 校验
def test_validate_qa_accepts_well_formed_text() -> None:
    ok_text = (
        "posts/123 标题:测试 作者:ann 点赞:3\n\n"
        "Q: Turnover 太高怎么办？\nA: 用 ts_decay_linear 平滑。\n\n"
        "Q: PC 过高怎么办？\nA: 池内正交剪枝，SC < 0.65。\n\n"
        "Q: D1 还是 D0？\nA: 严格 D1-only。\n"
    )
    ok, why = kb.validate_qa_text(ok_text, "123")
    assert ok, why


def test_validate_qa_rejects_missing_header_and_unpaired() -> None:
    assert kb.validate_qa_text("Q: a\nA: b", "123")[0] is False
    bad = "posts/123 标题:t\n\nQ: a\nA: b\n\nQ: c\nA: d\n\nQ: e\n"
    ok, why = kb.validate_qa_text(bad, "123")
    assert not ok and "unpaired" in why


def test_sanitize_qa_strips_fence_and_normalizes_id() -> None:
    raw = "```\nposts/999 标题:x\n\nQ: q\nA: a\n```"
    out = kb.sanitize_qa(raw, "42")
    assert out.startswith("posts/42 标题:x")
    assert out.endswith("A: a")
    assert not out.startswith("```")


# ------------------------------------------------------------------ 长帖切段与合并
def test_split_parts_bounds_and_covers_content() -> None:
    paras = [("段落%d。" % i) * 200 for i in range(30)]  # 每段约 1600 字符
    text = "\n\n".join(paras)
    parts = atomize.split_parts(text, max_chars=5000)
    assert len(parts) > 1
    assert all(len(p) <= 5000 for p in parts)
    assert "段落0" in parts[0] and "段落29" in parts[-1]
    assert text.replace("\n\n", "") == "".join(p.replace("\n\n", "") for p in parts)


def test_merge_qa_parts_dedupes_and_keeps_first_header() -> None:
    p1 = "posts/9 标题:A 作者:x 点赞:1\n\nQ: 重复问题\nA: 答案1\n\nQ: 唯一问题一\nA: a1"
    p2 = "posts/9 标题:A 作者:x 点赞:1\n\nQ: 重复问题\nA: 答案2\n\nQ: 唯一问题二\nA: a2"
    merged = atomize.merge_qa_parts([p1, p2], "9")
    assert merged.startswith("posts/9 标题:A")
    assert merged.count("重复问题") == 1
    assert "唯一问题一" in merged and "唯一问题二" in merged


# ------------------------------------------------------------------ 批量计划
def test_plan_jobs_skips_valid_and_sorts_by_size(tmp_path: Path) -> None:
    posts = tmp_path / "posts"
    out = tmp_path / "qa"
    posts.mkdir()
    out.mkdir()
    big_src = "x" * 900
    for pid, body in (("11111111", "a"), ("22222222", "b" * 300), ("33333333", big_src)):
        (posts / f"R001_A_标题_{pid}.md").write_text(
            f"# 标题{pid}\n\n- **作者**: ann\n- **发布时间/热度**: 1个月前, 得票: 5\n\n## 帖子正文\n\n{body}",
            encoding="utf-8",
        )
    good = (
        "posts/22222222 标题:x 作者:ann 点赞:5\n\nQ: q1\nA: a1\n\nQ: q2\nA: a2\n\nQ: q3\nA: a3\n"
    )
    (out / "22222222.qa.md").write_text(good, encoding="utf-8")
    (out / "11111111.qa.md").write_text("broken", encoding="utf-8")

    jobs = ingest_forum.plan_jobs(posts, out, limit=None)
    pids = [pid for _, pid, _ in jobs]
    assert pids == ["11111111", "33333333"], pids  # 22222222 已完成跳过；按体积升序


# ------------------------------------------------------------------ 双写日志
def test_setup_file_tee_writes_both_terminal_and_file(tmp_path, capsys) -> None:
    orig_out, orig_err = sys.stdout, sys.stderr
    try:
        log_path = kb.setup_file_tee("ingest_test", log_dir=tmp_path)
        print("tee-check-123", flush=True)
        captured = capsys.readouterr()
        assert "tee-check-123" in captured.out
        assert "tee-check-123" in log_path.read_text(encoding="utf-8")
        assert log_path.name.startswith("ingest_test_")
    finally:
        writer = sys.stdout
        sys.stdout, sys.stderr = orig_out, orig_err
        writer._file.close()


def test_setup_file_tee_reuses_writer_on_second_call(tmp_path) -> None:
    orig_out, orig_err = sys.stdout, sys.stderr
    try:
        kb.setup_file_tee("a", log_dir=tmp_path)
        writer = sys.stdout
        kb.setup_file_tee("b", log_dir=tmp_path)
        assert sys.stdout is writer
    finally:
        sys.stdout, sys.stderr = orig_out, orig_err
        writer._file.close()


# ------------------------------------------------------------------ MCP 懒加载
class _FakeQuery:
    def __init__(self, rows, where=None):
        self._rows = rows
        self._where = where

    def text(self, _q):
        return self

    def vector(self, _v):
        return self

    def where(self, clause):
        return _FakeQuery(self._rows, clause)

    def limit(self, n):
        rows = self._rows
        if self._where and "kind = " in self._where:
            want = self._where.split("kind = ")[1].strip().strip("'\"")
            rows = [r for r in rows if r.get("kind") == want]
        return _FakeQuery(rows[:n], self._where)

    def to_list(self):
        rows = self._rows
        if self._where and "kind = " in self._where:
            want = self._where.split("kind = ")[1].strip().strip("'\"")
            rows = [r for r in rows if r.get("kind") == want]
        return [dict(r) for r in rows]


class _FakeTable:
    def __init__(self, rows):
        self._rows = rows

    def search(self, *_a, **_k):
        return _FakeQuery(self._rows)


class _BrokenHybridTable(_FakeTable):
    """模拟 FTS 索引缺失：hybrid 通道抛错，纯向量通道仍可用。"""

    def search(self, *_a, **kwargs):
        if kwargs.get("query_type") == "hybrid":
            raise RuntimeError("FTS index unavailable")
        return _FakeQuery(self._rows)


class _FakeVec(list):
    def tolist(self):
        return list(self)


class _FakeModel:
    def encode(self, *_a, **_k):
        return _FakeVec([0.1] * 512)


def _reset_server_state() -> None:
    server._db_tables = None
    server._tables_sig = None
    kb._embedding_model = None
    server._original_md_cache.clear()


def test_server_import_is_lazy() -> None:
    assert hasattr(server, "mcp")
    assert server._db_tables is None and kb._embedding_model is None
    if not server.PLATFORM_PRELOAD:
        # Linux/macOS 走纯懒加载：进程启动不碰 torch/BGE
        assert "torch" not in sys.modules, "MCP 进程启动时严禁导入 torch"
        assert "sentence_transformers" not in sys.modules, "MCP 进程启动时严禁加载 BGE"
    else:
        # Windows 受 DLL 加载死锁限制，只在事件循环前预导入库，模型权重仍懒加载
        assert kb._embedding_model is None


def test_official_tool_puts_official_docs_first(monkeypatch) -> None:
    _reset_server_state()
    rows = [
        {"doc_id": "post:1:0", "post_id": "1", "kind": "admin_post",
         "text": "posts/1 标题:管理员帖\n正文内容"},
        {"doc_id": "doc:guide:0", "post_id": "", "kind": "official_doc",
         "text": "[官方准则] docs/guide.md 章节:门限\nTurnover 硬上限 70%。"},
    ]
    server._db_tables = {"official": _FakeTable(rows), "forum": _FakeTable([])}
    monkeypatch.setattr(server, "get_embedding_model", lambda: _FakeModel())

    out = server.search_wqb_official_guidelines("Turnover 上限", top_k=5)
    assert "官方指令级知识库" in out
    assert out.index("官方准则") < out.index("管理员帖"), "官方准则必须排在管理员帖之前"
    assert "Turnover 硬上限" in out


def test_forum_tool_back_references_original_markdown(monkeypatch) -> None:
    _reset_server_state()
    pid = "42184733027991"
    rows = [
        {"doc_id": f"post:{pid}", "post_id": pid, "kind": "forum_qa",
         "text": f"posts/{pid} 标题:浅谈我的一二三阶开发流程 作者:ES81271 点赞:19\n\nQ: 三阶怎么分工？\nA: 见正文。"},
    ]
    server._db_tables = {"official": _FakeTable([]), "forum": _FakeTable(rows)}
    monkeypatch.setattr(server, "get_embedding_model", lambda: _FakeModel())

    out = server.search_wqb_forum_experience("三阶开发流程", top_k=3)
    assert "社区高纯度经验长文原文" in out
    assert pid in out
    assert "【文章正文内容】" in out
    assert "浅谈我的一二三阶开发流程" in out  # 全文反查命中原始 Markdown


def _mk_rows(kind: str, n: int) -> list[dict]:
    """构造 official_doc / admin_post 两类行，doc_id 不重叠。"""
    rows = []
    for i in range(n):
        if kind == "official_doc":
            rows.append({
                "doc_id": f"doc:{i}", "post_id": "", "kind": "official_doc",
                "source": f"docs/guide_{i}.md",
                "text": f"[官方准则] docs/guide_{i}.md 章节:门限\nTurnover 上限 {i}%",
            })
        else:
            rows.append({
                "doc_id": f"post:{i}:0", "post_id": str(i), "kind": "admin_post",
                "source": f"admin_posts/{i}.md",
                "text": f"posts/{i} 标题:管理员帖 {i}\n正文 {i}",
            })
    return rows


def test_official_tool_keeps_admin_post_quota(monkeypatch) -> None:
    """回归：官方块不得独占 top_k，管理员帖必须拿到保底席位。"""
    _reset_server_state()
    server._db_tables = {
        "official": _FakeTable(_mk_rows("official_doc", 20) + _mk_rows("admin_post", 20)),
        "forum": _FakeTable([]),
    }
    monkeypatch.setattr(server, "get_embedding_model", lambda: _FakeModel())

    out = server.search_wqb_official_guidelines("Turnover 上限", top_k=15)
    assert out.count("| 官方准则 |") == 10
    assert out.count("| 管理员帖 |") == 5, "旧实现下管理员帖恒为 0"
    assert out.index("| 官方准则 |") < out.index("| 管理员帖 |"), "官方仍须排在前面"


def test_official_tool_backfills_when_official_short(monkeypatch) -> None:
    """官方块不足配额时，管理员帖回填到 top_k，总量不缩水。"""
    _reset_server_state()
    server._db_tables = {
        "official": _FakeTable(_mk_rows("official_doc", 2) + _mk_rows("admin_post", 20)),
        "forum": _FakeTable([]),
    }
    monkeypatch.setattr(server, "get_embedding_model", lambda: _FakeModel())

    out = server.search_wqb_official_guidelines("门限", top_k=15)
    assert out.count("| 官方准则 |") == 2
    assert out.count("| 管理员帖 |") == 13


def test_forum_tool_falls_back_to_chunk_text(monkeypatch) -> None:
    """回归：原文反查失败时，必须回退到已检索到的 QA 片段，不能只剩标题。"""
    _reset_server_state()
    pid = "90000000000001"  # 不在 reference/forum 内，反查必然失败
    rows = [{
        "doc_id": f"post:{pid}", "post_id": pid, "kind": "forum_qa",
        "text": (
            f"posts/{pid} 标题:无原文的帖子 作者:X 点赞:1\n\n"
            "Q: 问题一？\nA: 答案一。\n\nQ: 问题二？\nA: 答案二。"
        ),
    }]
    server._db_tables = {"official": _FakeTable([]), "forum": _FakeTable(rows)}
    monkeypatch.setattr(server, "get_embedding_model", lambda: _FakeModel())

    out = server.search_wqb_forum_experience("问题一", top_k=3)
    assert "【检索片段" in out
    assert "答案一。" in out and "问题二？" in out
    assert "【文章正文内容】" not in out, "该帖无原文，不应出现正文段"
    assert "（未找到原始 Markdown，仅返回检索片段）" not in out


# ------------------------------------------------------------------ 原文反查（staging 补齐）
def _write_post(path: Path, title: str = "标题") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# {title}\n\n**作者**: X\n得票: 1\n\n正文内容。", encoding="utf-8")


def _patch_original_dirs(monkeypatch, tmp_path) -> tuple[Path, Path, Path]:
    ref = tmp_path / "top100"
    admin = tmp_path / "admin"
    staging = tmp_path / "staging"
    monkeypatch.setattr(kb, "TOP100_DIR", ref)
    monkeypatch.setattr(kb, "ADMIN_DIR", admin)
    monkeypatch.setattr(kb, "STAGING_POSTS_DIR", staging)
    return ref, admin, staging


def test_find_original_md_covers_staging(monkeypatch, tmp_path) -> None:
    """回归：原文反查必须覆盖 staging 快照（旧实现只扫 reference，11k+ 篇反查失败）。"""
    ref, _admin, staging = _patch_original_dirs(monkeypatch, tmp_path)
    _write_post(ref / "R001_X_11111111111111.md", "榜单帖")
    _write_post(staging / "普通帖_22222222222222.md", "快照帖")

    assert kb.find_original_md("22222222222222") == staging / "普通帖_22222222222222.md"
    assert kb.find_original_md("11111111111111") == ref / "R001_X_11111111111111.md"
    assert kb.find_original_md("33333333333333") is None


def test_find_original_md_reference_wins_and_picks_up_new_files(monkeypatch, tmp_path) -> None:
    """同 ID 同时存在时 reference 优先；目录新增文件后索引自动重建可见。"""
    ref, _admin, staging = _patch_original_dirs(monkeypatch, tmp_path)
    _write_post(ref / "R001_X_44444444444444.md", "榜单帖")
    _write_post(staging / "普通帖_44444444444444.md", "快照帖")

    hit = kb.find_original_md("44444444444444")
    assert hit == ref / "R001_X_44444444444444.md", "reference 优先于 staging"

    _write_post(staging / "新增帖_55555555555555.md", "新增")
    assert kb.find_original_md("55555555555555") == staging / "新增帖_55555555555555.md", \
        "目录新增文件后必须能反查到（索引按目录签名失效）"


def test_forum_tool_reads_staging_original(monkeypatch, tmp_path) -> None:
    """端到端回归：staging 帖子必须返回【文章正文内容】，不再退化成只有 QA 片段。"""
    _reset_server_state()
    _ref, _admin, staging = _patch_original_dirs(monkeypatch, tmp_path)
    pid = "66666666666666"
    _write_post(staging / f"快照帖_{pid}.md", "快照帖标题")
    rows = [{
        "doc_id": f"post:{pid}", "post_id": pid, "kind": "forum_qa",
        "text": f"posts/{pid} 标题:快照帖标题 作者:X 点赞:1\n\nQ: 问题？\nA: 答案。",
    }]
    server._db_tables = {"official": _FakeTable([]), "forum": _FakeTable(rows)}
    monkeypatch.setattr(server, "get_embedding_model", lambda: _FakeModel())

    out = server.search_wqb_forum_experience("问题", top_k=3)
    assert "【检索片段" in out and "【文章正文内容】" in out
    assert "正文内容。" in out
    assert out.index("【检索片段") < out.index("【文章正文内容】"), "命中片段必须排在原文之前"


# ------------------------------------------------------------------ 共享 BGE 单例（QA + 模板）
def _ensure_scripts_on_path() -> None:
    scripts_dir = str(FORUM_KB_DIR.parent)  # scripts/
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)


def test_shared_bge_singleton_between_forum_and_templates(monkeypatch) -> None:
    """回归：同进程 QA 检索与模板检索必须共用 kb_common 的进程级 BGE 单例。"""
    _ensure_scripts_on_path()
    from template_kb import embedding as tpl_embedding

    _reset_server_state()
    sentinel = object()
    monkeypatch.setattr(kb, "_embedding_model", sentinel)
    try:
        assert server.get_embedding_model() is sentinel
        assert tpl_embedding.get_model() is sentinel
    finally:
        monkeypatch.setattr(kb, "_embedding_model", None)


def test_template_kb_model_constants_align_with_kb_common() -> None:
    """回归：模板库模型/指令常量与 QA 库单一真源一致（re-export，防副本漂移）。"""
    _ensure_scripts_on_path()
    from template_kb import kb as tpl_kb

    assert tpl_kb.MODEL_NAME == kb.MODEL_NAME
    assert tpl_kb.MODEL_DIR == kb.MODEL_DIR
    assert tpl_kb.QUERY_INSTRUCTION == kb.QUERY_INSTRUCTION
    assert tpl_kb.resolve_model_path() == kb.resolve_model_path()


# ------------------------------------------------------------------ 增量建库（content_hash）
class _CountingModel:
    """记录 encode 过的文本、返回固定维度向量，不加载 torch。"""

    def __init__(self) -> None:
        self.encoded: list[str] = []

    def encode(self, texts, **_kwargs):
        import numpy as np

        self.encoded.extend(texts)
        return np.ones((len(texts), 4), dtype="float32")


def _index_rows() -> list[dict]:
    return [
        {"doc_id": "d1", "post_id": "1", "kind": "forum_qa", "title": "t1", "source": "s1", "text": "alpha"},
        {"doc_id": "d2", "post_id": "2", "kind": "forum_qa", "title": "t2", "source": "s2", "text": "beta"},
        {"doc_id": "d3", "post_id": "3", "kind": "forum_qa", "title": "t3", "source": "s3", "text": "gamma"},
    ]


def test_build_index_incremental_only_embeds_changed_rows(tmp_path) -> None:
    """增量建库：未变行复用旧向量，只重嵌新增/变更行，删除行同步移除。"""
    import lancedb

    import build_index

    db = lancedb.connect(str(tmp_path))
    model = _CountingModel()
    rows = _index_rows()

    assert build_index.build_table(db, "tbl", rows, model) == 3
    assert model.encoded == ["alpha", "beta", "gamma"], "首次必须全量嵌入"

    # 无变化：零嵌入、零重写
    model.encoded.clear()
    assert build_index.build_table(db, "tbl", rows, model) == 3
    assert model.encoded == [], "无变化重建不得重嵌"

    # 改一行：只重嵌这一行
    changed = [dict(r) for r in rows]
    changed[1]["text"] = "beta v2"
    model.encoded.clear()
    assert build_index.build_table(db, "tbl", changed, model) == 3
    assert model.encoded == ["beta v2"], "只应重嵌变更行"

    # 删一行 + 加一行：只嵌新增行
    shrunk = [dict(r) for r in changed[:2]]
    shrunk.append(
        {"doc_id": "d4", "post_id": "4", "kind": "forum_qa", "title": "t4", "source": "s4", "text": "delta"}
    )
    model.encoded.clear()
    assert build_index.build_table(db, "tbl", shrunk, model) == 3
    assert model.encoded == ["delta"], "只应重嵌新增行"
    table = db.open_table("tbl")
    arrow = table.to_arrow()
    assert "content_hash" in arrow.column_names
    assert {r["doc_id"] for r in arrow.to_pylist()} == {"d1", "d2", "d4"}

    # --full：强制全量重嵌
    model.encoded.clear()
    assert build_index.build_table(db, "tbl", shrunk, model, incremental=False) == 3
    assert model.encoded == ["alpha", "beta v2", "delta"]


def test_build_index_migrates_legacy_table_without_content_hash(tmp_path) -> None:
    """旧表没有 content_hash 列（增量改造前建的）：一次性全量重嵌完成迁移。"""
    import lancedb

    import build_index

    db = lancedb.connect(str(tmp_path / "legacy"))
    legacy_row = {"doc_id": "x1", "post_id": "1", "kind": "forum_qa", "title": "t", "source": "s", "text": "old"}
    db.create_table("tbl", [{**legacy_row, "vector": [0.1, 0.1, 0.1, 0.1]}])
    model = _CountingModel()

    assert build_index.build_table(db, "tbl", [legacy_row], model) == 1
    assert model.encoded == ["old"], "旧表缺 content_hash 列时须全量重嵌迁移"
    assert "content_hash" in db.open_table("tbl").to_arrow().column_names


# ------------------------------------------------------------------ 表缓存自动失效（index_meta 签名）
class _FakeLanceDB:
    """最小 fake lancedb：记录 connect / open_table 次数，验证 get_tables 重载行为。"""

    def __init__(self) -> None:
        self.connects = 0
        self.opened: list[str] = []

    def connect(self, _path):
        self.connects += 1
        return self

    def list_tables(self):
        return [server.OFFICIAL_TABLE]

    def open_table(self, name):
        self.opened.append(name)
        return {"name": name, "opened_at": self.connects}


def test_get_tables_reloads_when_index_meta_changes(monkeypatch, tmp_path) -> None:
    """表缓存自动失效：index_meta.json 的 built_at 变化后 get_tables 自动重载。"""
    _reset_server_state()
    fake = _FakeLanceDB()
    monkeypatch.setitem(sys.modules, "lancedb", fake)
    monkeypatch.setattr(server, "DB_DIR", tmp_path)
    monkeypatch.setattr(server, "DB_PATH", str(tmp_path))
    meta = tmp_path / "index_meta.json"
    meta.write_text(json.dumps({"built_at": "2026-12-17T10:00:00"}), encoding="utf-8")

    t1 = server.get_tables()
    assert fake.connects == 1
    assert server.get_tables() is t1, "meta 未变时必须复用缓存"
    assert fake.connects == 1

    # build_index 重写 meta（built_at 变化）→ 下次调用自动重载
    meta.write_text(json.dumps({"built_at": "2026-12-17T10:05:00"}), encoding="utf-8")
    t2 = server.get_tables()
    assert t2 is not t1, "built_at 变化后必须重载表"
    assert fake.connects == 2
    assert server.get_tables() is t2


def test_get_tables_reloads_when_meta_first_appears(monkeypatch, tmp_path) -> None:
    """先起服务、后建索引：meta 从缺失到出现也必须触发重载。"""
    _reset_server_state()
    fake = _FakeLanceDB()
    monkeypatch.setitem(sys.modules, "lancedb", fake)
    monkeypatch.setattr(server, "DB_DIR", tmp_path)
    monkeypatch.setattr(server, "DB_PATH", str(tmp_path))

    t1 = server.get_tables()
    assert fake.connects == 1
    assert server.get_tables() is t1

    (tmp_path / "index_meta.json").write_text(
        json.dumps({"built_at": "2026-12-17T10:00:00"}), encoding="utf-8"
    )
    t2 = server.get_tables()
    assert t2 is not t1, "meta 首次出现后必须重载"
    assert fake.connects == 2


def _mk_forum_rows(n: int) -> list[dict]:
    """n 篇互不相同的假帖子，post_id 不会命中 reference/forum 真实文件。"""
    base = 80000000000000
    return [{
        "doc_id": f"post:{base + i}", "post_id": str(base + i), "kind": "forum_qa",
        "text": f"posts/{base + i} 标题:帖子 {i}\n\nQ: 问题 {i}？\nA: 答案 {i}。",
    } for i in range(n)]


def test_forum_tool_respects_small_top_k(monkeypatch) -> None:
    """回归：top_k < 7 时不得超发（旧实现 core 恒取 7 篇）。"""
    _reset_server_state()
    server._db_tables = {"official": _FakeTable([]), "forum": _FakeTable(_mk_forum_rows(30))}
    monkeypatch.setattr(server, "get_embedding_model", lambda: _FakeModel())

    assert server.search_wqb_forum_experience("问题", top_k=3).count("【社区经验文档") == 3
    assert server.search_wqb_forum_experience("问题", top_k=1).count("【社区经验文档") == 1


def test_forum_tool_same_query_is_deterministic(monkeypatch) -> None:
    """回归：种子化采样后，同一 query 两次调用结果必须完全一致。"""
    _reset_server_state()
    server._db_tables = {"official": _FakeTable([]), "forum": _FakeTable(_mk_forum_rows(30))}
    monkeypatch.setattr(server, "get_embedding_model", lambda: _FakeModel())

    first = server.search_wqb_forum_experience("问题", top_k=10)
    second = server.search_wqb_forum_experience("问题", top_k=10)
    assert first == second
    assert first.count("【社区经验文档") == 10


def test_forum_tool_random_can_be_disabled(monkeypatch) -> None:
    """WQB_KB_FORUM_RANDOM=0 时按排序取前 top_k 篇，不再抽样。"""
    _reset_server_state()
    server._db_tables = {"official": _FakeTable([]), "forum": _FakeTable(_mk_forum_rows(30))}
    monkeypatch.setattr(server, "get_embedding_model", lambda: _FakeModel())
    monkeypatch.setenv("WQB_KB_FORUM_RANDOM", "0")

    out = server.search_wqb_forum_experience("问题", top_k=10)
    base = 80000000000000
    assert out.count("【社区经验文档") == 10
    assert f"文章ID: {base + 9}" in out
    assert f"文章ID: {base + 10}" not in out


def test_query_seed_is_stable_and_query_specific() -> None:
    """种子必须跨进程稳定：md5 前 8 字节，不能用受 PYTHONHASHSEED 影响的 hash()。"""
    assert server._query_seed("怎么降低 turnover") == server._query_seed("怎么降低 turnover")
    assert server._query_seed("怎么降低 turnover") != server._query_seed("怎么提高 sharpe")
    assert isinstance(server._query_seed("x"), int)


# ------------------------------------------------------------------ 评测脚本
def test_eval_rank_posts_dedupes_by_post_and_caps() -> None:
    """chunk 排名折叠成帖子排名：同帖只取首次出现，且遵守 cap。"""
    rows = [
        {"post_id": "1", "text": ""},
        {"post_id": "1", "text": ""},
        {"post_id": "", "text": "posts/2 标题:x"},
        {"post_id": "3", "text": ""},
    ]
    assert eval_retrieval._rank_posts(rows, cap=30) == ["1", "2", "3"]
    assert eval_retrieval._rank_posts(rows, cap=2) == ["1", "2"]
    assert eval_retrieval._rank_posts([], cap=30) == []


def test_eval_build_set_writes_valid_cases(tmp_path, monkeypatch) -> None:
    """build 产出的每条都必须有 query / post_id，且 query 非空。"""
    qa = tmp_path / "qa"
    qa.mkdir()
    (qa / "111.qa.md").write_text(
        "posts/111 标题:测试帖 作者:X 点赞:1\n\nQ: 这个报错怎么解决？\nA: 这样解决。\n",
        encoding="utf-8",
    )
    out = tmp_path / "eval_set.jsonl"
    monkeypatch.setattr(eval_retrieval.kb, "QA_DIR", qa)
    monkeypatch.setattr(eval_retrieval, "EVAL_PATH", out)

    assert eval_retrieval.build_eval_set(10, 42) == 0
    lines = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(lines) == 1
    assert lines[0]["post_id"] == "111"
    assert lines[0]["query"] == "这个报错怎么解决？"
    assert lines[0]["mode"] == "verbatim"


def test_hybrid_logs_degradation(monkeypatch, capsys) -> None:
    """回归：hybrid 失败降级为纯向量时必须留痕，不能静默。"""
    _reset_server_state()
    server._db_tables = {"official": _BrokenHybridTable(_mk_rows("official_doc", 3)), "forum": _FakeTable([])}
    monkeypatch.setattr(server, "get_embedding_model", lambda: _FakeModel())

    out = server.search_wqb_official_guidelines("门限", top_k=3)
    assert "降级为纯向量" in capsys.readouterr().err
    assert "Turnover 上限" in out, "降级后仍应返回纯向量结果"


def test_forum_tool_snippet_precedes_original(monkeypatch) -> None:
    """回归：有原文时也必须先给命中片段，再给原文。

    旧实现只返回原文前缀，把已检索到的 chunk 丢掉；原文超过 cap 被截断时，
    答案可能落在被切掉的后半段 —— 帖子找对了，内容却没给出去。
    """
    _reset_server_state()
    pid = "42184733027991"  # 该帖在 reference/forum 下有原文
    rows = [{
        "doc_id": f"post:{pid}", "post_id": pid, "kind": "forum_qa",
        "text": f"posts/{pid} 标题:浅谈我的一二三阶开发流程 作者:ES81271 点赞:19\n\nQ: 三阶怎么分工？\nA: 命中片段内容ABC。",
    }]
    server._db_tables = {"official": _FakeTable([]), "forum": _FakeTable(rows)}
    monkeypatch.setattr(server, "get_embedding_model", lambda: _FakeModel())

    out = server.search_wqb_forum_experience("三阶开发流程", top_k=3)
    assert "【检索片段" in out and "【文章正文内容】" in out
    assert out.index("【检索片段") < out.index("【文章正文内容】"), "命中片段必须排在原文之前"
    assert "命中片段内容ABC。" in out


def test_original_cap_env_truncates(monkeypatch) -> None:
    """WQB_KB_ORIGINAL_CHARS 可调原文预算，且截断发生在输出时（缓存不存截断结果）。"""
    _reset_server_state()
    pid = "42184733027991"
    rows = [{
        "doc_id": f"post:{pid}", "post_id": pid, "kind": "forum_qa",
        "text": f"posts/{pid} 标题:浅谈我的一二三阶开发流程 作者:ES81271 点赞:19\n\nQ: q\nA: a",
    }]
    server._db_tables = {"official": _FakeTable([]), "forum": _FakeTable(rows)}
    monkeypatch.setattr(server, "get_embedding_model", lambda: _FakeModel())
    monkeypatch.setenv("WQB_KB_ORIGINAL_CHARS", "100")

    out = server.search_wqb_forum_experience("三阶开发流程", top_k=1)
    assert "已截断，完整原文见 reference/forum" in out
    assert len(server._original_md_cache[pid]) > 100, "缓存里应是未截断原文"


def test_tools_report_missing_index_gracefully(monkeypatch) -> None:
    _reset_server_state()
    server._db_tables = {}
    monkeypatch.setattr(server, "get_embedding_model", lambda: _FakeModel())
    assert "官方表不存在" in server.search_wqb_official_guidelines("x")
    assert "论坛经验表不存在" in server.search_wqb_forum_experience("x")


def test_empty_query_short_circuits() -> None:
    assert "query 为空" in server.search_wqb_official_guidelines("  ")
    assert "query 为空" in server.search_wqb_forum_experience("")


# ------------------------------------------------------------------ MCP 传输配置
def test_mcp_config_defaults_to_stdio_localhost() -> None:
    cfg = server._read_mcp_config({})
    assert cfg["transport"] == "stdio"
    assert cfg["host"] == "127.0.0.1"
    assert cfg["port"] == 8000
    assert cfg["path"] == "/mcp"


def test_mcp_config_reads_http_env_and_port_fallback() -> None:
    cfg = server._read_mcp_config(
        {
            "MCP_TRANSPORT": "streamable-http",
            "MCP_HOST": "0.0.0.0",
            "MCP_PORT": "9100",
            "MCP_STREAMABLE_HTTP_PATH": "/kb",
        }
    )
    assert cfg["transport"] == "streamable-http"
    assert cfg["host"] == "0.0.0.0"
    assert cfg["port"] == 9100
    assert cfg["path"] == "/kb"

    bad = server._read_mcp_config({"MCP_PORT": "not-a-port"})
    assert bad["port"] == 8000


# ------------------------------------------------------------------ LLM 通道
class _FakeMessage:
    def __init__(self, content: str):
        self.content = content


class _FakeChoice:
    def __init__(self, content: str):
        self.message = _FakeMessage(content)


class _FakeCompletion:
    def __init__(self, content: str):
        self.choices = [_FakeChoice(content)]


class _FakeCompletions:
    def __init__(self, captured: dict):
        self._captured = captured

    def create(self, **kwargs):
        self._captured.update(kwargs)
        return _FakeCompletion("posts/7 标题:x\n\nQ: q\nA: a")


class _FakeChat:
    def __init__(self, captured: dict):
        self.completions = _FakeCompletions(captured)


class _FakeOpenAIClient:
    def __init__(self, captured: dict, **kwargs):
        captured["ctor"] = kwargs
        self.chat = _FakeChat(captured)


def _patch_openai(monkeypatch, captured: dict, raise_exc: Exception | None = None):
    import openai

    def _factory(**kwargs):
        if raise_exc is not None:
            raise raise_exc
        return _FakeOpenAIClient(captured, **kwargs)

    monkeypatch.setattr(openai, "OpenAI", _factory)


def test_openai_llm_parses_choices_content(monkeypatch) -> None:
    monkeypatch.setattr(atomize, "LLM_BASE_URL", "http://127.0.0.1:8317/v1")
    monkeypatch.setattr(atomize, "LLM_API_KEY", "secret")
    captured: dict = {}
    _patch_openai(monkeypatch, captured)

    status, resp, err = atomize.call_openai_llm("prompt", model="deepseek-v4.1-flash", timeout=10)
    assert status == "ok" and "posts/7" in resp and err == ""
    assert captured["ctor"]["base_url"] == "http://127.0.0.1:8317/v1"
    assert captured["ctor"]["api_key"] == "secret"
    assert captured["model"] == "deepseek-v4.1-flash"
    assert captured["messages"][0]["content"] == "prompt"
    assert captured["temperature"] == 0.2


def test_openai_llm_reports_error(monkeypatch) -> None:
    monkeypatch.setattr(atomize, "LLM_BASE_URL", "http://127.0.0.1:8317/v1")
    monkeypatch.setattr(atomize, "LLM_API_KEY", "")
    captured: dict = {}
    _patch_openai(monkeypatch, captured, raise_exc=RuntimeError("boom"))

    status, resp, err = atomize.call_openai_llm("p", timeout=10)
    assert status is None and resp == "" and "llm_error" in err


def test_openai_llm_reports_missing_config(monkeypatch) -> None:
    monkeypatch.setattr(atomize, "LLM_BASE_URL", "")
    monkeypatch.setattr(atomize, "MODEL", "")
    status, resp, err = atomize.call_openai_llm("p", model="", timeout=10)
    assert status is None and resp == "" and "未配置" in err


# ------------------------------------------------------------------ 额外目录切块
def test_collect_extra_rows_chunks_official_doc(tmp_path: Path) -> None:
    doc = tmp_path / "帮助文章_12345678901234.md"
    doc.write_text(
        "# 帮助文章\n\n- **链接**: https://x/articles/12345678901234\n\n正文段落，" + ("内容。" * 40),
        encoding="utf-8",
    )
    rows = ingest_official.collect_extra_rows([tmp_path])
    assert rows
    assert all(r["kind"] == "official_doc" for r in rows)
    assert all(r["post_id"] == "" for r in rows)
    assert "12345678901234" in rows[0]["source"] or doc.name in rows[0]["source"]
    assert rows[0]["text"].strip()


def test_collect_extra_rows_missing_dir_is_noop(tmp_path: Path) -> None:
    rows = ingest_official.collect_extra_rows([tmp_path / "nope"])
    assert rows == []


# ------------------------------------------------------------------ AST 校验
def test_all_forum_kb_modules_are_ast_clean() -> None:
    files = sorted(FORUM_KB_DIR.glob("*.py"))
    assert len(files) >= 5
    for p in files:
        tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        # 禁止顶层重型导入（懒加载红线）
        if p.name == "server.py":
            top = {n.names[0].name.split(".")[0] for n in tree.body
                   if isinstance(n, ast.Import)}
            top |= {n.module.split(".")[0] for n in tree.body
                    if isinstance(n, ast.ImportFrom) and n.module}
            assert "torch" not in top and "sentence_transformers" not in top
