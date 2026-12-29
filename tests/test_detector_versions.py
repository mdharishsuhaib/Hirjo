import unittest

from recruitshield.detector import inspect
from recruitshield.detector_compare import compare_versions


FEE = "Pay INR 2500 as a refundable onboarding fee to confirm your position."
HARMLESS = "Please attend the interview on Monday at the published office address."


class DetectorVersionTests(unittest.TestCase):
    def test_v1_remains_the_default(self):
        report = inspect(FEE, rules_only=True)
        self.assertEqual(report["detector_version"], "v1")
        self.assertEqual(report["risk"], "High Risk")

    def test_v2_preserves_v1_risk_and_never_declares_safe(self):
        for text in (FEE, HARMLESS, "We never ask candidates to pay registration fees."):
            with self.subTest(text=text):
                v1 = inspect(text, rules_only=True, version="v1")
                v2 = inspect(text, rules_only=True, version="v2")
                self.assertEqual(v2["detector_version"], "v2")
                self.assertEqual(v2["risk"], v1["risk"])
                self.assertEqual(v2["investigation"]["outcome"], v1["investigation"]["outcome"])
                self.assertTrue(v2["never_declared_safe"])
                self.assertEqual(len(v2["investigation"]["three_questions"]), 3)
                self.assertFalse(any(item["verified"] for item in v2["investigation"]["three_questions"]))
                self.assertNotEqual(v2["risk"], "Safe")

    def test_unknown_detector_version_is_rejected(self):
        with self.assertRaises(ValueError):
            inspect(FEE, rules_only=True, version="v3")

    def test_holdout_is_not_used_for_tuning(self):
        report = compare_versions([
            {"case_id": "D1", "split": "development", "text": FEE},
            {"case_id": "H1", "split": "holdout", "text": HARMLESS},
        ])
        self.assertFalse(report["holdout_used_for_tuning"])
        self.assertTrue(report["development"]["agreement"])
        self.assertTrue(report["holdout"]["agreement"])
        self.assertEqual(report["development"]["size"], 1)
        self.assertEqual(report["holdout"]["size"], 1)


if __name__ == "__main__":
    unittest.main()
