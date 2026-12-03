# -*- coding: utf-8 -*-
"""template_kb Stage1 单测：白名单、片段抽取、静态校验、骨架归一。"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from template_kb import audit, fragments  # noqa: E402


class AllowedOperatorsTest(unittest.TestCase):
    def test_whitelist_excludes_forbidden(self):
        allowed = audit.build_allowed_operators()
        self.assertIsInstance(allowed, set)
        self.assertGreater(len(allowed), 0)
        for forbidden in {"trade_when", "add", "multiply"}:
            self.assertNotIn(forbidden, allowed)

    def test_whitelist_excludes_no_permission_ops(self):
        # 账号当前无权限（非 Decision #3 策略禁令），同样不进白名单，但拒绝原因另归类
        allowed = audit.build_allowed_operators()
        self.assertNotIn("rank_by_side", allowed)

    def test_whitelist_drops_vec_and_regression(self):
        allowed = audit.build_allowed_operators()
        self.assertTrue(all(not n.startswith("vec_") for n in allowed))
        self.assertTrue(all("regression" not in n for n in allowed))


class ExtractFragmentsTest(unittest.TestCase):
    def test_fenced_block_emits_statement(self):
        text = "说明：\n```\nrank(ts_mean(close, 22))\n```\n"
        rows = fragments.extract_fragments(text)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["format"], "FENCED")
        self.assertEqual(rows[0]["raw_expression"], "rank(ts_mean(close, 22))")

    def test_inline_code_emits_statement(self):
        text = "用 `rank(close)` 试试"
        rows = fragments.extract_fragments(text)
        inline = [r for r in rows if r["format"] == "INLINE"]
        self.assertEqual(len(inline), 1)
        self.assertEqual(inline[0]["raw_expression"], "rank(close)")

    def test_python_script_is_not_fast_expression(self):
        text = "```\nimport numpy as np\ny = np.mean(x)\n```"
        rows = fragments.extract_fragments(text)
        for row in rows:
            payload, reason = audit.strict_unary(row)
            self.assertIsNone(payload)  # 脚本/变量不得作为模板通过
            self.assertNotEqual(reason, None)


class StrictUnaryTest(unittest.TestCase):
    def _check(self, expression: str):
        return audit.strict_unary({"raw_expression": expression, "local_names": []})

    def test_valid_single_field_template_passes(self):
        payload, reason = self._check("rank(ts_mean(close, 22))")
        self.assertIsNotNone(payload, reason)
        self.assertEqual(payload["field"], "close")
        self.assertIn("rank", payload["calls"])
        self.assertIn("ts_mean", payload["calls"])

    def test_forbidden_operator_rejected(self):
        payload, reason = self._check("add(close, open)")
        self.assertIsNone(payload)
        self.assertEqual(reason, "FORBIDDEN_OPERATOR")

    def test_no_permission_operator_classified_separately(self):
        # rank_by_side 是账号无权限，不是 Decision #3 禁令；拦截但原因单独归类
        payload, reason = self._check("rank_by_side(close)")
        self.assertIsNone(payload)
        self.assertEqual(reason, "NO_PERMISSION_OPERATOR:rank_by_side")

    def test_forbidden_binary_star_rejected(self):
        # 裸 * 与 multiply() 等价，Decision #3 同闸；常数缩放也不例外（对齐生产粗闸）
        payload, reason = self._check("ts_mean(close, 22) * 0.5")
        self.assertIsNone(payload)
        self.assertEqual(reason, "FORBIDDEN_BINARY_SYMBOL:*")

    def test_forbidden_binary_plus_rejected(self):
        payload, reason = self._check("rank(close) + ts_mean(close, 22)")
        self.assertIsNone(payload)
        self.assertEqual(reason, "FORBIDDEN_BINARY_SYMBOL:+")

    def test_unary_minus_and_subtract_division_allowed(self):
        # 一元负号保留方向位；减法 subtract、除法 divide 不在禁令内
        for expression in ("-rank(close)", "ts_mean(close, 22) - ts_mean(close, 5)",
                           "ts_mean(close, 22) / ts_std_dev(close, 22)"):
            payload, reason = self._check(expression)
            self.assertIsNotNone(payload, f"{expression} -> {reason}")

    def test_unknown_operator_rejected(self):
        payload, reason = self._check("frobnicate(close)")
        self.assertIsNone(payload)
        self.assertTrue(reason.startswith("UNKNOWN_OR_UNAPPROVED"))

    def test_multiple_fields_rejected(self):
        payload, reason = self._check("ts_mean(close, 22) - ts_mean(open, 5)")
        self.assertIsNone(payload)
        self.assertTrue(reason.startswith("MULTIPLE_FIELDS"))

    def test_chinese_prose_rejected(self):
        payload, reason = self._check("rank(净利润)")
        self.assertIsNone(payload)
        self.assertEqual(reason, "UNBOUND_CONCEPT_OR_PROSE")

    def test_non_numeric_window_rejected(self):
        payload, reason = self._check("ts_mean(close, abc)")
        self.assertIsNone(payload)
        self.assertIn(reason.split(":")[0], {"LOCAL_PARAMETER_DOMAIN", "LOCAL_VALIDATOR", "UNRESOLVED_IDENTIFIER", "MULTIPLE_FIELDS_OR_UNBOUND_PARAMETERS"})

    def test_self_comparison_rejected(self):
        payload, reason = self._check("ts_corr(close, close, 22)")
        self.assertIsNone(payload)
        self.assertEqual(reason, "TRIVIAL_SELF_COMPARISON")


class SkeletonTest(unittest.TestCase):
    def test_canonical_skeleton_normalizes_group_number_string(self):
        skeleton = audit.canonical_skeleton("group_zscore(ts_mean(close, 22), subindustry)")
        self.assertEqual(skeleton, "group_zscore(ts_mean(close,N),GROUP)")

    def test_audit_field_becomes_slot(self):
        skeleton = audit.canonical_skeleton("rank(ts_mean(audit_field, 20))")
        self.assertEqual(skeleton, "rank(ts_mean({field},N))")

    def test_skeleton_hash_stable(self):
        a = audit.skeleton_hash(audit.canonical_skeleton("rank(ts_mean(close, 22))"))
        b = audit.skeleton_hash(audit.canonical_skeleton("rank(ts_mean(close, 20))"))
        self.assertEqual(a, b)  # 窗口数字归一为 N，骨架相同

    def test_leading_minus_sign_is_preserved(self):
        # 方向位不得丢弃：-x 与 x 是方向相反的两个骨架
        neg = audit.canonical_skeleton("-rank(close, 22)")
        pos = audit.canonical_skeleton("rank(close, 22)")
        self.assertEqual(neg, "-rank(close,N)")
        self.assertNotEqual(audit.skeleton_hash(neg), audit.skeleton_hash(pos))


class FieldFamilyTest(unittest.TestCase):
    def test_family_classification(self):
        self.assertEqual(audit.field_family("close"), "base")
        self.assertEqual(audit.field_family("mdl110_volume"), "mdl110")
        self.assertIsNone(audit.field_family("x"))
        self.assertIsNone(audit.field_family(None))
        self.assertTrue(audit.field_family("some_custom_field").startswith("other:"))


class PayloadTest(unittest.TestCase):
    def test_nesting_depth_is_ast_depth(self):
        payload, reason = audit.strict_unary({"raw_expression": "rank(ts_mean(close, 22))", "local_names": []})
        self.assertIsNotNone(payload, reason)
        self.assertEqual(payload["nesting_depth"], 3)
        self.assertEqual(payload["field_family"], "base")


if __name__ == "__main__":
    unittest.main()
