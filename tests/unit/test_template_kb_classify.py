# -*- coding: utf-8 -*-
"""template_kb Stage3a 单测：结构分类、复杂度/热度分层、退化检测。"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from template_kb import classify  # noqa: E402


def _tpl(skeleton: str, ops: list[str], origins: int = 1, flags: dict | None = None) -> dict:
    return {
        "template_id": "tpl.test",
        "skeleton": skeleton,
        "skeleton_sha256": "a" * 64,
        "operator_list": ops,
        "origins": [{"post_id": str(i)} for i in range(origins)],
        "flags": flags or {},
    }


class TestClassify(unittest.TestCase):
    def test_categories(self):
        self.assertEqual(classify.classify(_tpl("rank({field})", ["rank"]), set())["category"],
                         "cross_sectional")
        self.assertEqual(classify.classify(_tpl("ts_mean({field},N)", ["ts_mean"]), set())["category"],
                         "time_series")
        self.assertEqual(classify.classify(_tpl("group_mean({field},N,GROUP)", ["group_mean"]), set())["category"],
                         "group_relative")
        self.assertEqual(classify.classify(_tpl("log({field})", ["log"]), set())["category"],
                         "unary_transform")
        # 多族 / 多算子 → composite
        self.assertEqual(
            classify.classify(_tpl("rank(ts_mean({field},N))", ["rank", "ts_mean"]), set())["category"],
            "composite")

    def test_complexity(self):
        self.assertEqual(classify.classify(_tpl("a({field})", ["x"]), set())["template_class"],
                         "simple_unary")
        self.assertEqual(
            classify.classify(_tpl("f(g({field}))", ["f", "g"]), set())["template_class"],
            "two_stage")
        self.assertEqual(
            classify.classify(_tpl("f(g(h({field})))", ["f", "g", "h"]), set())["template_class"],
            "composite_nested")

    def test_heat(self):
        self.assertEqual(classify.classify(_tpl("x({field})", ["x"], 1), set())["heat"],
                         "single_source")
        self.assertEqual(classify.classify(_tpl("x({field})", ["x"], 5), set())["heat"], "shared")
        self.assertEqual(classify.classify(_tpl("x({field})", ["x"], 12), set())["heat"], "consensus")

    def test_degenerate_self_op(self):
        self.assertTrue(classify._degenerate("ts_mean({field},N)-ts_mean({field},N)"))
        self.assertTrue(classify._degenerate("ts_mean({field},N)/ts_mean({field},N)"))
        self.assertTrue(classify._degenerate("{field}-{field}"))
        # 嵌套同构自减 / 自除也应判退化
        self.assertTrue(classify._degenerate("rank(ts_mean({field},N))-rank(ts_mean({field},N))"))
        self.assertTrue(classify._degenerate("group_zscore(ts_mean({field},N),GROUP)/group_zscore(ts_mean({field},N),GROUP)"))
        # 合法标准化比值两侧不同，不判退化
        self.assertFalse(classify._degenerate("ts_mean({field},N)/ts_std_dev({field},N)"))
        self.assertFalse(classify._degenerate("ts_delta({field},N)/ts_delay({field},N)"))
        self.assertFalse(classify._degenerate("rank(ts_mean({field},N))-rank(ts_std_dev({field},N))"))

    def test_risk_and_legacy(self):
        t = classify.classify(
            _tpl("log({field})", ["log"], 3, {"domain_sensitive": True}),
            {"a" * 64})
        self.assertEqual(t["risk_review"], ["domain_sensitive"])
        self.assertTrue(t["legacy_overlap"])
        self.assertFalse(t["degenerate"])

    def test_degenerate_flagged_in_risk(self):
        t = classify.classify(_tpl("ts_sum({field},N)-ts_sum({field},N)", ["ts_sum"]), set())
        self.assertTrue(t["degenerate"])
        self.assertIn("degenerate_self_op", t["risk_review"])


if __name__ == "__main__":
    unittest.main()
