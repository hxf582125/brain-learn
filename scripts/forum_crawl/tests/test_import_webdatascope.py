# -*- coding: utf-8 -*-
"""scripts/forum_crawl/import_webdatascope.py 单测。

覆盖：字段映射容错、md 头部可被 kb_common.extract_meta 解析、文件名尾部 id
可被 article_id_from_path 解析、HTML 清洗（代码块/链接/列表/空标签/图片）、
空正文（且无评论）跳过、正文缺失但评论有内容保留、管理员分类、去重与 --force、dry-run 不落盘。
"""
from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

import kb_common as kb
import import_webdatascope as imp


# --------------------------------------------------------------------------
# 夹具
def _post(**overrides: dict) -> dict:
    base = {
        "id": "8888777766665555",
        "url": "https://support.worldquantbrain.com/hc/zh-cn/community/posts/8888777766665555",
        "title": "测试帖 Alpha 挖掘流程",
        "author": "ES81271",
        "authorId": "123",
        "datetime": "2个月前",
        "createdAt": "",
        "updatedAt": "",
        "voteNum": 19,
        "commentNum": 1,
        "topicId": "c1",
        "postContent": "<p>正文 <strong>加粗</strong> 与 <code>rank(x,5)</code></p>",
        "status": "",
        "apiUrl": "",
        "comments": {},
        "lastCrawledAt": "",
    }
    base.update(overrides)
    return base


def _comment(**overrides: dict) -> dict:
    base = {
        "id": "c1",
        "postId": "8888777766665555",
        "url": "",
        "author": "XW23690",
        "authorId": "",
        "commentTimeDatetime": "1个月前",
        "createdAt": "",
        "updatedAt": "",
        "commentContent": "<p>评论内容 <em>斜体</em></p>",
        "voteNum": 3,
        "apiUrl": "",
    }
    base.update(overrides)
    return base


def _article(**overrides: dict) -> dict:
    base = {
        "id": "9876543210001",
        "url": "https://support.worldquantbrain.com/hc/zh-cn/articles/9876543210001",
        "title": "如何配置 API Token",
        "author": "KH94146",
        "authorId": "",
        "datetime": "3天前",
        "createdAt": "",
        "updatedAt": "",
        "sectionId": "sec1",
        "categoryId": "cat1",
        "voteNum": 5,
        "commentNum": 0,
        "articleContent": "<p>帮助正文段落。</p>",
        "apiUrl": "",
        "lastCrawledAt": "",
    }
    base.update(overrides)
    return base


def _state() -> dict:
    return {
        "byCommunity": {
            "c1": {
                "id": "c1",
                "url": "",
                "title": "顾问专属论坛",
                "description": "",
                "followers": 0,
                "topics": {
                    "p1": _post(),
                    "p2": _post(
                        id="7777666655554444",
                        author="WL13229",
                        title="管理员公告帖",
                        postContent="<p>管理员正文</p>",
                    ),
                    "p3": _post(
                        id="6666555544443333",
                        title="空正文帖",
                        postContent="",
                        comments={"c": _comment(commentContent="   ")},
                    ),
                },
            }
        },
        "byCategory": {
            "cat1": {
                "id": "cat1",
                "url": "",
                "title": "入门指南",
                "description": "",
                "sections": {
                    "sec1": {
                        "id": "sec1",
                        "url": "",
                        "title": "新手必读",
                        "categoryId": "cat1",
                        "parentSectionId": "",
                        "description": "",
                        "articles": {"a1": _article()},
                    }
                },
            }
        },
    }


# --------------------------------------------------------------------------
# 字段映射与头部解析
def test_negative_vote_clamped_to_zero() -> None:
    assert imp._clean_votes(-1) == "0"
    assert imp._clean_votes(3) == "3"
    assert imp._clean_votes(None) == "0"
    assert imp._clean_votes("") == "0"


def test_field_fallbacks_default_to_unknown() -> None:
    post = _post(author="", datetime="", voteNum=None, comments={})
    md = imp.render_post_md(post, [])
    title, author, votes = kb.extract_meta(md)
    assert title == "测试帖 Alpha 挖掘流程"
    assert author == imp.UNKNOWN_AUTHOR
    assert votes == "0"
    assert imp.UNKNOWN_DATE in md


def test_post_md_header_is_parseable_by_kb_common() -> None:
    comment = _comment()
    post = _post(comments={"c1": comment})
    md = imp.render_post_md(post, [comment])
    title, author, votes = kb.extract_meta(md)
    assert title == "测试帖 Alpha 挖掘流程"
    assert author == "ES81271"
    assert votes == "19"
    assert "## 讨论与评论 (1)" in md
    assert "### 评论 #1 (作者: XW23690, 时间: 1个月前)" in md
    assert "*斜体*" in md


def test_article_md_includes_category_path() -> None:
    md = imp.render_article_md(_article(), "入门指南", "新手必读")
    title, author, votes = kb.extract_meta(md)
    assert title == "如何配置 API Token"
    assert author == "KH94146"
    assert votes == "5"
    assert "- **分类路径**: 入门指南 / 新手必读" in md
    assert "## 文章正文" in md


# --------------------------------------------------------------------------
# 文件名与 id 反查
def test_filename_trailing_id_roundtrips() -> None:
    entry_id = "8888777766665555"
    path = Path(imp.build_filename("测试帖 Alpha 挖掘流程", entry_id))
    assert path.name.endswith(f"_{entry_id}.md")
    assert kb.article_id_from_path(path) == entry_id


def test_slug_keeps_brackets_and_drops_illegal_chars() -> None:
    slug = imp.slugify("[Alpha Idea] 标题: 100%", "id")
    assert slug.startswith("[Alpha Idea]")
    assert ":" not in slug and "%" not in slug
    assert imp.slugify("   ", "999988887777") == "999988887777"


def test_self_check_passes_for_rendered_post(tmp_path: Path) -> None:
    post = _post()
    md = imp.render_post_md(post, [])
    path = tmp_path / imp.build_filename(post["title"], post["id"])
    assert imp.self_check(md, post["id"], path) == []


def test_self_check_flags_id_mismatch() -> None:
    md = imp.render_post_md(_post(), [])
    path = Path("x_222233334444.md")
    problems = imp.self_check(md, "111122223333", path)
    assert any("id_mismatch" in p for p in problems)


# --------------------------------------------------------------------------
# HTML → Markdown 清洗
def test_html_strips_script_style_and_empty_tags() -> None:
    html = (
        "<p>正文 <strong>加粗</strong> 与 <code>rank(x,5)</code></p>"
        "<ul><li>要点一</li><li>要点二</li></ul>"
        "<pre>print(1)</pre>"
        "<script>alert('bad')</script>"
        "<style>.x{color:red}</style>"
        "<span></span>"
    )
    md = imp.html_to_markdown(html)
    assert "alert" not in md
    assert "color:red" not in md
    assert "**加粗**" in md
    assert "`rank(x,5)`" in md
    assert "- 要点一" in md
    assert "- 要点二" in md
    assert "```" in md
    assert "print(1)" in md


def test_relative_link_is_prefixed() -> None:
    md = imp.html_to_markdown("<a href='/hc/zh-cn/community/topics/1'>话题</a>")
    assert "[话题](https://support.worldquantbrain.com/hc/zh-cn/community/topics/1)" in md


def test_br_inside_pre_keeps_line_breaks() -> None:
    md = imp.html_to_markdown("<pre>line a<br>line b<br>line c</pre>")
    assert "line a\nline b\nline c" in md


def test_many_consecutive_br_does_not_overflow() -> None:
    # 代码帖常见数千个 <br> 换行：void 标签不压栈，递归深度不应随 br 数量增长。
    html = "<pre>" + "<br>".join(f"line {i}" for i in range(3000)) + "</pre>"
    md = imp.html_to_markdown(html)
    assert "line 0" in md
    assert "line 2999" in md


def test_deep_nesting_falls_back_to_plain_text() -> None:
    html = "<div>" * 300 + "deep text" + "</div>" * 300
    md = imp.html_to_markdown(html)
    assert "deep text" in md


def test_nbsp_normalized_and_data_image_dropped_external_kept() -> None:
    html = "<p>a\xa0b</p><img src='data:image/png;base64,AAA' alt='内嵌'/><img src='/img/a.png' alt='图'/>"
    md = imp.html_to_markdown(html)
    assert "a b" in md
    assert "base64" not in md
    assert "![图](https://support.worldquantbrain.com/img/a.png)" in md


# --------------------------------------------------------------------------
# 收集 / 分类 / 跳过 / 去重
def test_empty_body_and_empty_comment_are_skipped(tmp_path: Path) -> None:
    result = imp.run_import(_state(), tmp_path, force=True)
    empty_ids = {s["id"] for s in result.skipped_empty}
    assert "6666555544443333" in empty_ids  # 空正文帖
    assert any(s["kind"] == "comment" and s["post_id"] == "6666555544443333" for s in result.skipped_empty)
    # 空正文帖不落盘
    assert not list((tmp_path / "posts").rglob("*6666555544443333.md"))


def test_empty_body_with_comments_is_kept(tmp_path: Path) -> None:
    """回归：正文缺失但评论有实质内容时不跳过，写出 md 并标注原帖正文缺失。"""
    state = _state()
    state["byCommunity"]["c1"]["topics"]["p4"] = _post(
        id="5555444433332222",
        title="正文缺失但评论有答案",
        postContent="",
        comments={"c1": _comment(commentContent="<p>用 if_else() 和 backfill() 可以解决。</p>")},
    )
    result = imp.run_import(state, tmp_path, force=True)
    empty_ids = {s["id"] for s in result.skipped_empty}
    assert "5555444433332222" not in empty_ids, "正文空但评论有内容不得 skip"
    hits = list((tmp_path / "posts").rglob("*5555444433332222.md"))
    assert len(hits) == 1
    text = hits[0].read_text(encoding="utf-8")
    assert imp.EMPTY_BODY_PLACEHOLDER in text
    assert "用 if_else() 和 backfill() 可以解决。" in text


def test_admin_and_regular_buckets(tmp_path: Path) -> None:
    result = imp.run_import(_state(), tmp_path, force=True)
    paths = {p["id"]: p["path"] for p in result.planned}
    assert "admin/WL13229" in paths["7777666655554444"].replace("\\", "/")
    assert "regular" in paths["8888777766665555"].replace("\\", "/")
    assert result.posts_written == 2


def test_dedupe_skips_existing_and_force_overrides(tmp_path: Path) -> None:
    imp.run_import(_state(), tmp_path, force=True)
    second = imp.run_import(_state(), tmp_path, force=False)
    dup_ids = {s["id"] for s in second.skipped_duplicate}
    assert {"8888777766665555", "7777666655554444", "9876543210001"} <= dup_ids
    assert second.posts_written == 0
    assert second.articles_written == 0

    forced = imp.run_import(_state(), tmp_path, force=True)
    assert forced.posts_written == 2
    assert forced.articles_written == 1


def test_only_articles_filters_posts(tmp_path: Path) -> None:
    result = imp.run_import(_state(), tmp_path, only="articles", force=True)
    assert result.posts_written == 0
    assert result.articles_written == 1


def test_limit_caps_written_entries(tmp_path: Path) -> None:
    result = imp.run_import(_state(), tmp_path, limit=1, force=True)
    assert result.posts_written + result.articles_written == 1


def test_dry_run_writes_nothing(tmp_path: Path) -> None:
    result = imp.run_import(_state(), tmp_path, dry_run=True, force=True)
    assert result.posts_written == 2
    assert result.articles_written == 1
    assert not tmp_path.exists() or not list(tmp_path.rglob("*.md"))


def test_load_state_rejects_malformed_json(tmp_path: Path) -> None:
    p = tmp_path / "bad.json"
    p.write_text("{not json", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        imp.load_state(p)


def test_load_state_accepts_wrapped_payload(tmp_path: Path) -> None:
    p = tmp_path / "state.json"
    p.write_text(json.dumps({"state": _state()}, ensure_ascii=False), encoding="utf-8")
    state = imp.load_state(p)
    assert "byCommunity" in state


def test_module_parses_without_heavy_imports() -> None:
    src = Path(__file__).resolve().parents[1] / "import_webdatascope.py"
    tree = ast.parse(src.read_text(encoding="utf-8"), filename=str(src))
    top = {
        n.names[0].name.split(".")[0]
        for n in tree.body
        if isinstance(n, ast.Import)
    }
    top |= {
        n.module.split(".")[0]
        for n in tree.body
        if isinstance(n, ast.ImportFrom) and n.module
    }
    assert "playwright" not in top
    assert "bs4" not in top
    assert "beautifulsoup4" not in top


def test_admin_index_fallback_for_empty_author(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # 导出作者缺失时，按 reference 管理员子目录的旧帖回退分类到对应作者。
    admin_dir = tmp_path / "admin_posts" / "WL13229"
    admin_dir.mkdir(parents=True)
    (admin_dir / "旧帖_5555444433332222.md").write_text(
        "# 旧帖\n\n- **作者**: WL13229\n", encoding="utf-8"
    )
    monkeypatch.setattr(kb, "ADMIN_DIR", admin_dir)
    monkeypatch.setattr(kb, "TOP100_DIR", tmp_path / "top100")

    state = {
        "byCommunity": {
            "c1": {"id": "c1", "topics": {
                "p": _post(id="5555444433332222", author="", title="旧帖")
            }}
        },
        "byCategory": {},
    }
    result = imp.run_import(state, tmp_path / "out", force=True)
    assert result.posts_written == 1
    planned = result.planned[0]
    assert planned["bucket"] == "admin"
    assert "admin/WL13229" in planned["path"].replace("\\", "/")
    assert result.unclassified_authors == 0


def test_reference_admin_subdir_is_deduped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    admin_dir = tmp_path / "admin_posts" / "KH94146"
    admin_dir.mkdir(parents=True)
    (admin_dir / "公告_5555444433331111.md").write_text("# 公告\n", encoding="utf-8")
    monkeypatch.setattr(kb, "ADMIN_DIR", admin_dir)
    monkeypatch.setattr(kb, "TOP100_DIR", tmp_path / "top100")

    state = {
        "byCommunity": {
            "c1": {"id": "c1", "topics": {
                "p": _post(id="5555444433331111", title="公告")
            }}
        },
        "byCategory": {},
    }
    result = imp.run_import(state, tmp_path / "out", force=False)
    assert result.posts_written == 0
    assert any(s["id"] == "5555444433331111" for s in result.skipped_duplicate)


def test_default_admin_author_constant() -> None:
    assert imp.ADMIN_AUTHORS == {"WL13229", "KH94146"}
    assert imp.classify_author("WL13229", imp.ADMIN_AUTHORS) == "admin"
    assert imp.classify_author("ES81271", imp.ADMIN_AUTHORS) == "regular"
