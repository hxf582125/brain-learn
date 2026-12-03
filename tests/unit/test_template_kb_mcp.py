# -*- coding: utf-8 -*-
"""Stage3b 单测：server.py 第三个模板工具的薄封装（fake retriever，不连库不加载模型）。"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "forum_kb"))

import server  # noqa: E402


class _FakeRetriever:
    def __init__(self, rows=None, raise_exc: Exception | None = None):
        self.rows = rows or []
        self.raise_exc = raise_exc
        self.calls: dict | None = None

    def search(self, **kwargs):
        self.calls = kwargs
        if self.raise_exc:
            raise self.raise_exc
        return self.rows

    def format_rows(self, rows, query: str = ""):
        return f"FAKE_OUT rows={len(rows)} q={query}"


class TestTemplateTool(unittest.TestCase):
    def setUp(self):
        self._original = server._template_retriever

    def tearDown(self):
        server._template_retriever = self._original

    def test_forwards_filters_and_formats(self):
        fake = _FakeRetriever(rows=[{"template_id": "tpl.x"}])
        server._template_retriever = lambda: fake
        out = server.search_wqb_templates(
            query="组内排名", operator="group_rank", legacy="no", top_k=3
        )
        self.assertIn("FAKE_OUT", out)
        self.assertEqual(fake.calls["operator"], "group_rank")
        self.assertEqual(fake.calls["legacy"], "no")
        self.assertEqual(fake.calls["top_k"], 3)
        self.assertEqual(fake.calls["query"], "组内排名")

    def test_empty_strings_become_none(self):
        fake = _FakeRetriever()
        server._template_retriever = lambda: fake
        server.search_wqb_templates(query="  ", operator="", category="")
        self.assertIsNone(fake.calls["operator"])
        self.assertIsNone(fake.calls["category"])
        self.assertEqual(fake.calls["query"], "")

    def test_exception_falls_back_to_message(self):
        fake = _FakeRetriever(raise_exc=RuntimeError("boom"))
        server._template_retriever = lambda: fake
        out = server.search_wqb_templates(query="x")
        self.assertIn("模板检索失败", out)
        self.assertIn("boom", out)


if __name__ == "__main__":
    unittest.main()
