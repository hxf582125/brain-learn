# -*- coding: utf-8 -*-
"""Stage3b 单测：retriever 混合召回/结构化过滤/格式化（fake 表与模型，不加载 torch）。"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from template_kb import embedding, retriever, texts  # noqa: E402


def _row(skeleton: str, ops: list[str], **over) -> dict:
    tpl = {
        "template_id": "tpl." + skeleton[:6].replace("{", ""),
        "skeleton": skeleton,
        "operator_list": ops,
        "category": over.pop("category", "time_series"),
        "template_class": "two_stage",
        "heat": over.pop("heat", "shared"),
        "source_side": "FORUM_NEW",
        "field_type": "MATRIX",
        "legacy_overlap": over.pop("legacy", False),
        "risk_review": over.pop("risk", []),
        "origins": [{"post_id": "1"}],
        "economic_idea": None,
    }
    tpl.update(over)
    return texts.to_row(tpl)


class _FakeQuery:
    def __init__(self, rows, vector_called=False):
        self._rows = rows
        self._vector = vector_called

    def text(self, _q):
        return self

    def vector(self, _v):
        return _FakeQuery(self._rows, True)

    def where(self, _w):
        return self

    def limit(self, _n):
        return self

    def to_list(self):
        return [dict(r) for r in self._rows]


class _FakeTable:
    def __init__(self, rows):
        self._rows = rows
        self.vector_search_used = False
        self.full_scan_used = False

    def search(self, *_a, **_k):
        if _k.get("query_type") == "hybrid" or _a and _a[0] is not None:
            self.vector_search_used = True
            return _FakeQuery(self._rows)
        self.full_scan_used = True
        return _FakeQuery(self._rows)


class _EmptyVectorTable(_FakeTable):
    """语义/向量检索恒为空、但全表扫描有数据的表（模拟 0 召回场景）。"""

    def search(self, *_a, **_k):
        if _k.get("query_type") == "hybrid" or (_a and _a[0] is not None):
            self.vector_search_used = True
            return _FakeQuery([])
        self.full_scan_used = True
        return _FakeQuery(self._rows)


class _FakeModel:
    def encode(self, *_a, **_k):
        class V(list):
            def tolist(self):
                return list(self)

        return V([0.1] * 512)


class TestRetriever(unittest.TestCase):
    def setUp(self):
        retriever._table = None
        # 保存原函数，tearDown 恢复，避免测试替换模块属性后污染后续用例
        self._orig_open_table = retriever._open_table
        self._orig_get_model = embedding.get_model
        self.rows = [
            _row("ts_mean({field},N)", ["ts_mean"]),
            _row("group_rank({field},GROUP)", ["group_rank"], category="cross_sectional"),
            _row("ts_delta({field},N)", ["ts_delta"], heat="consensus"),
        ]

    def tearDown(self):
        retriever._open_table = self._orig_open_table
        embedding.get_model = self._orig_get_model

    def test_hybrid_search_applies_operator_filter(self):
        table = _FakeTable(self.rows)
        retriever._open_table = lambda: table
        embedding.get_model = lambda: _FakeModel()
        out = retriever.search("时序", operator="group_rank", top_k=5)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["skeleton"], "group_rank({field},GROUP)")
        self.assertTrue(table.vector_search_used)

    def test_structured_only_uses_full_scan(self):
        table = _FakeTable(self.rows)
        retriever._open_table = lambda: table
        out = retriever.search("", heat="consensus", top_k=5)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["operators"], ["ts_delta"])
        self.assertTrue(table.full_scan_used)
        self.assertFalse(table.vector_search_used)

    def test_missing_table_returns_empty(self):
        retriever._open_table = lambda: None
        self.assertEqual(retriever.search("任何查询"), [])

    def test_structured_fallback_when_semantic_empty(self):
        # 语义/词法双通道恒为空（模拟历史 0 召回），但存在 operator 过滤时应触发全表扫描兜底
        table = _EmptyVectorTable(self.rows)
        retriever._open_table = lambda: table
        embedding.get_model = lambda: _FakeModel()
        out = retriever.search("任何查询", operator="ts_delta", top_k=5)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["skeleton"], "ts_delta({field},N)")
        self.assertTrue(table.vector_search_used)
        self.assertTrue(table.full_scan_used)

    def test_no_fallback_without_filter(self):
        # 语义召回为空且无结构化过滤时，不做全表扫描（不返回噪声）
        table = _EmptyVectorTable(self.rows)
        retriever._open_table = lambda: table
        embedding.get_model = lambda: _FakeModel()
        out = retriever.search("任何查询", top_k=5)
        self.assertEqual(out, [])
        self.assertFalse(table.full_scan_used)

    def test_legacy_filter(self):
        retriever._open_table = lambda: _FakeTable(self.rows)
        self.assertEqual(retriever.search("", legacy="yes"), [])
        self.assertEqual(len(retriever.search("", legacy="no")), 3)

    def test_format_rows_with_meta(self):
        retriever._open_table = lambda: _FakeTable(self.rows)
        out = retriever.search("", heat="consensus")
        text = retriever.format_rows(out, "波动")
        self.assertIn("模板骨架库", text)
        self.assertIn("ts_delta({field},N)", text)
        self.assertIn("高共识", text)

    def test_format_empty_message(self):
        text = retriever.format_rows([], "x")
        self.assertIn("未匹配", text)

    def test_risk_review_surface(self):
        rows = [_row("log({field})", ["log"], risk=["domain_sensitive"])]
        retriever._open_table = lambda: _FakeTable(rows)
        out = retriever.search("")
        self.assertEqual(out[0]["risk_review"], ["domain_sensitive"])
        self.assertIn("domain_sensitive", retriever.format_rows(out))


class TestOpenTableCache(unittest.TestCase):
    """表缓存自动失效：index_meta.json 签名变化后 _open_table 自动重载。"""

    def test_reloads_when_meta_changes(self):
        import json
        import tempfile
        from unittest import mock

        class _FakeLance:
            connects = 0

            def connect(self, _path):
                _FakeLance.connects += 1
                return self

            def list_tables(self):
                return [retriever.TEMPLATE_TABLE]

            def open_table(self, name):
                return {"name": name, "opened_at": _FakeLance.connects}

        with tempfile.TemporaryDirectory() as td:
            meta = Path(td) / "index_meta.json"
            meta.write_text(json.dumps({"built_at": "t1"}), encoding="utf-8")
            fake = _FakeLance()
            old_table, old_sig = retriever._table, retriever._table_sig
            retriever._table = None
            retriever._table_sig = None
            try:
                with mock.patch.object(retriever, "TEMPLATE_DB_DIR", Path(td)), \
                        mock.patch.dict(sys.modules, {"lancedb": fake}):
                    t1 = retriever._open_table()
                    self.assertIsNotNone(t1)
                    self.assertIs(retriever._open_table(), t1)
                    self.assertEqual(_FakeLance.connects, 1)

                    meta.write_text(json.dumps({"built_at": "t2"}), encoding="utf-8")
                    t2 = retriever._open_table()
                    self.assertIsNot(t2, t1, "built_at 变化后必须重载表")
                    self.assertEqual(_FakeLance.connects, 2)
                    self.assertIs(retriever._open_table(), t2)
            finally:
                retriever._table, retriever._table_sig = old_table, old_sig


if __name__ == "__main__":
    unittest.main()
