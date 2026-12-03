# -*- coding: utf-8 -*-
"""template_kb Stage3a 单测：查询过滤逻辑。"""
import sys
import unittest
from argparse import Namespace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from template_kb import query  # noqa: E402


def _tpl(**over) -> dict:
    tpl = {
        "template_id": "tpl." + "a" * 16,
        "skeleton": "group_rank(ts_mean({field},N),GROUP)",
        "skeleton_sha256": "a" * 64,
        "operator_list": ["group_rank", "ts_mean"],
        "field_type": "MATRIX",
        "source_side": "FORUM_NEW",
        "status": "UNTESTED",
        "flags": {"decision3_compliant": True, "single_dataset": True,
                  "market_constant": False, "domain_sensitive": False,
                  "window_overflow": False, "blocklist_match": False},
        "raw_expression": ["group_rank(ts_mean(close,20), industry)"],
        "origins": [{"source_path": "x.md"}],
    }
    tpl.update(over)
    return tpl


def _args(**over) -> Namespace:
    base = dict(operator=None, group_slot=False, no_group=False, source_side=None,
                field_type=None, status="UNTESTED", flag=None, skeleton=None, keyword=None)
    base.update(over)
    return Namespace(**base)


class QueryMatchTest(unittest.TestCase):
    def test_operator_and_filter(self):
        self.assertTrue(query.matches(_tpl(), _args(operator=["ts_mean", "group_rank"])))
        self.assertFalse(query.matches(_tpl(), _args(operator=["ts_zscore"])))

    def test_group_slot_filter(self):
        self.assertTrue(query.matches(_tpl(), _args(group_slot=True)))
        self.assertFalse(query.matches(_tpl(), _args(no_group=True)))
        no_group = _tpl(skeleton="rank({field})", operator_list=["rank"])
        self.assertTrue(query.matches(no_group, _args(no_group=True)))

    def test_source_side_filter(self):
        self.assertTrue(query.matches(_tpl(), _args(source_side=["FORUM_NEW"])))
        self.assertFalse(query.matches(_tpl(), _args(source_side=["ADMIN_ORIGINAL"])))

    def test_flag_filter(self):
        flagged = _tpl(flags={"domain_sensitive": True, "single_dataset": True})
        self.assertTrue(query.matches(flagged, _args(flag=["domain_sensitive"])))
        self.assertFalse(query.matches(_tpl(), _args(flag=["domain_sensitive"])))

    def test_skeleton_lookup(self):
        self.assertTrue(query.matches(_tpl(), _args(skeleton="tpl." + "a" * 16)))
        self.assertTrue(query.matches(_tpl(), _args(skeleton="a" * 64)))
        self.assertFalse(query.matches(_tpl(), _args(skeleton="bbbb")))

    def test_status_filter(self):
        self.assertTrue(query.matches(_tpl(), _args(status="UNTESTED")))
        self.assertFalse(query.matches(_tpl(status="KEEP"), _args(status="UNTESTED")))

    def test_status_none_matches_all(self):
        self.assertTrue(query.matches(_tpl(status="KEEP"), _args(status=None)))
        self.assertTrue(query.matches(_tpl(status="UNTESTED"), _args(status=None)))


if __name__ == "__main__":
    unittest.main()
