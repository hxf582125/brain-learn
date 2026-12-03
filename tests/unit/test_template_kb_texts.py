# -*- coding: utf-8 -*-
"""Stage3b 单测：检索文本构造、表行 payload、结构化过滤纯函数（不依赖 lancedb/模型）。"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from template_kb import texts  # noqa: E402


def _tpl(**over) -> dict:
    base = {
        "template_id": "tpl.abc123",
        "skeleton": "rank({field})",
        "operator_list": ["rank"],
        "category": "cross_sectional",
        "template_class": "simple_unary",
        "heat": "consensus",
        "source_side": "FORUM_NEW",
        "field_type": "MATRIX",
        "legacy_overlap": False,
        "risk_review": [],
        "origins": [{"post_id": "1"}, {"post_id": "2"}],
        "economic_idea": None,
    }
    base.update(over)
    return base


class TestComposeText(unittest.TestCase):
    def test_text_contains_skeleton_ops_and_cn_labels(self):
        text = texts.compose_text(_tpl())
        self.assertIn("rank({field})", text)
        self.assertIn("rank", text)
        self.assertIn("截面排名", text)
        self.assertIn("高共识", text)
        self.assertIn("新骨架", text)

    def test_legacy_label_and_idea(self):
        text = texts.compose_text(_tpl(legacy_overlap=True, economic_idea="动量反转"))
        self.assertIn("旧目录重合", text)
        self.assertIn("动量反转", text)

    def test_no_dummy_idea_when_empty(self):
        text = texts.compose_text(_tpl(economic_idea=None))
        self.assertNotIn("经济假设", text)


class TestToRow(unittest.TestCase):
    def test_row_fields_and_json_strings(self):
        row = texts.to_row(_tpl(operator_list=["rank", "ts_mean"], risk_review=["market_constant"]))
        self.assertEqual(row["template_id"], "tpl.abc123")
        self.assertEqual(row["skeleton"], "rank({field})")
        self.assertEqual(json.loads(row["operator_list"]), ["rank", "ts_mean"])
        self.assertEqual(json.loads(row["risk_review"]), ["market_constant"])
        self.assertEqual(row["legacy_overlap"], "no")
        self.assertEqual(row["origins_count"], 2)
        self.assertIn("text", row)

    def test_legacy_yes(self):
        row = texts.to_row(_tpl(legacy_overlap=True))
        self.assertEqual(row["legacy_overlap"], "yes")


class TestMatchesFilter(unittest.TestCase):
    def _row(self, **over) -> dict:
        row = texts.to_row(_tpl(**over))
        return row

    def test_operator_match_and_mismatch(self):
        row = self._row()
        self.assertTrue(texts.matches_filter(row, operator="rank"))
        self.assertFalse(texts.matches_filter(row, operator="ts_mean"))

    def test_category_heat_side_legacy(self):
        row = self._row()
        self.assertTrue(texts.matches_filter(row, category="cross_sectional"))
        self.assertTrue(texts.matches_filter(row, heat="consensus"))
        self.assertTrue(texts.matches_filter(row, source_side="FORUM_NEW"))
        self.assertTrue(texts.matches_filter(row, legacy="no"))
        self.assertFalse(texts.matches_filter(row, category="time_series"))
        self.assertFalse(texts.matches_filter(row, legacy="yes"))

    def test_empty_filters_pass_all(self):
        row = self._row()
        self.assertTrue(texts.matches_filter(row))

    def test_bad_operator_json_treated_empty(self):
        row = self._row()
        row["operator_list"] = "not-json"
        self.assertFalse(texts.matches_filter(row, operator="rank"))


if __name__ == "__main__":
    unittest.main()
