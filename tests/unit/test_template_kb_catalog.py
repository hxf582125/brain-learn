# -*- coding: utf-8 -*-
"""template_kb Stage2 单测：聚合去重、隔离判定、来源推断。"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from template_kb import catalog  # noqa: E402


def _candidate(sha: str, skeleton: str, formula: str, bucket: str, rel_path: str,
                raw: str, calls: list[str], post_id: str = "123",
                field: str = "close", family: str | None = "base") -> dict:
    return {
        "post_id": post_id,
        "bucket": bucket,
        "rel_path": rel_path,
        "source_sha256": "x" * 64,
        "line": 1,
        "extraction_format": "FENCED",
        "local_names": [],
        "raw_expression": raw,
        "formula": formula,
        "canonical_formula_skeleton": skeleton,
        "skeleton_sha256": sha,
        "function_count": len(calls),
        "total_operator_count": len(calls),
        "field": field,
        "field_family": family,
        "nesting_depth": 2,
        "calls": calls,
    }


class AggregateTest(unittest.TestCase):
    def test_dedupe_same_skeleton_merges_origins(self):
        rows = [
            _candidate("a" * 64, "rank(ts_mean({field},N))", "rank(ts_mean(audit_field,22))",
                       "posts", "staging/forum_import/posts/regular/1.md",
                       "rank(ts_mean(close,22))", ["rank", "ts_mean"], "111"),
            _candidate("a" * 64, "rank(ts_mean({field},N))", "rank(ts_mean(audit_field,20))",
                       "posts", "staging/forum_import/posts/regular/2.md",
                       "rank(ts_mean(returns,20))", ["rank", "ts_mean"], "222"),
        ]
        out = catalog.aggregate(rows)
        self.assertEqual(len(out), 1)
        self.assertEqual(len(out[0]["origins"]), 2)
        self.assertEqual(len(out[0]["raw_expression"]), 2)
        self.assertEqual(set(out[0]["operator_list"]), {"rank", "ts_mean"})

    def test_distinct_skeletons_kept_separate(self):
        rows = [
            _candidate("a" * 64, "rank({field})", "rank(audit_field)",
                       "posts", "p/1.md", "rank(close)", ["rank"], "1"),
            _candidate("b" * 64, "zscore({field})", "zscore(audit_field)",
                       "posts", "p/2.md", "zscore(close)", ["zscore"], "2"),
        ]
        self.assertEqual(len(catalog.aggregate(rows)), 2)

    def test_same_family_single_dataset_flag(self):
        rows = [
            _candidate("a" * 64, "ts_mean({field},N)", "ts_mean(audit_field,22)",
                       "posts", "p/1.md", "ts_mean(close,22)", ["ts_mean"], "1",
                       field="close", family="base"),
            _candidate("a" * 64, "ts_mean({field},N)", "ts_mean(audit_field,20)",
                       "posts", "p/2.md", "ts_mean(volume,20)", ["ts_mean"], "2",
                       field="volume", family="base"),
        ]
        out = catalog.aggregate(rows)
        self.assertTrue(out[0]["flags"]["single_dataset"])
        self.assertEqual(out[0]["field_families"], ["base"])

    def test_cross_family_marked_multi_dataset(self):
        rows = [
            _candidate("a" * 64, "ts_mean({field},N)", "ts_mean(audit_field,22)",
                       "posts", "p/1.md", "ts_mean(close,22)", ["ts_mean"], "1",
                       field="close", family="base"),
            _candidate("a" * 64, "ts_mean({field},N)", "ts_mean(audit_field,20)",
                       "posts", "p/2.md", "ts_mean(mdl110_volume,20)", ["ts_mean"], "2",
                       field="mdl110_volume", family="mdl110"),
        ]
        out = catalog.aggregate(rows)
        self.assertFalse(out[0]["flags"]["single_dataset"])
        self.assertEqual(set(out[0]["field_families"]), {"base", "mdl110"})


class ClassifyTest(unittest.TestCase):
    def _tpl(self, skeleton: str, ops: list[str], raw: list[str]):
        sha = catalog.skeleton_hash(skeleton)
        return {
            "template_id": "tpl." + sha[:16],
            "skeleton": skeleton,
            "skeleton_sha256": sha,
            "operator_list": ops,
            "raw_expression": raw,
            "flags": {},
        }

    def test_blocked_normalized_expression_quarantined(self):
        blocked = catalog.load_blocked_skeletons(catalog.load_blocklist_config())
        tpl = self._tpl("ts_backfill(ts_backfill({field},N),N)",
                        ["ts_backfill"], ["ts_backfill(ts_backfill(close,120),120)"])
        reasons = catalog.classify_flags(tpl, catalog.load_blocklist_config(), blocked)
        self.assertIn("BLOCKED_NORMALIZED_EXPRESSION", reasons)
        self.assertTrue(tpl["flags"]["blocklist_match"])

    def test_clean_template_has_no_reason(self):
        blocked = catalog.load_blocked_skeletons(catalog.load_blocklist_config())
        tpl = self._tpl("rank(ts_mean({field},N))", ["rank", "ts_mean"],
                        ["rank(ts_mean(close,22))"])
        reasons = catalog.classify_flags(tpl, catalog.load_blocklist_config(), blocked)
        self.assertEqual(reasons, [])

    def test_market_constant_flagged_when_group_is_market(self):
        tpl = self._tpl("group_mean({field},N,GROUP)", ["group_mean"],
                        ["group_mean(close,1,market)"])
        catalog.classify_flags(tpl, catalog.load_blocklist_config(), set())
        self.assertTrue(tpl["flags"]["market_constant"])

    def test_source_side_inference(self):
        self.assertEqual(catalog.infer_source_side("reference", "reference/forum/admin_posts/x.md"),
                         "ADMIN_ORIGINAL")
        self.assertEqual(catalog.infer_source_side("reference", "reference/forum/top100/x.md"),
                         "TOP100_2026Q4")
        self.assertEqual(catalog.infer_source_side("reference", "reference/forum/other_notes/x.md"),
                         "REFERENCE_OTHER")
        self.assertEqual(catalog.infer_source_side("posts", "staging/.../x.md"), "FORUM_NEW")


if __name__ == "__main__":
    unittest.main()
