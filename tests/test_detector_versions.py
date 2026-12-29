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
                if v2["investigation"].get("v2_review_signals") and v1["risk"] != "High Risk":
                    self.assertEqual(v2["investigation"]["outcome"], "SUSPICIOUS")
                else:
                    self.assertEqual(v2["investigation"]["outcome"], v1["investigation"]["outcome"])
                self.assertTrue(v2["never_declared_safe"])
                self.assertEqual(len(v2["investigation"]["three_questions"]), 3)
                self.assertFalse(any(item["verified"] for item in v2["investigation"]["three_questions"]))
                self.assertNotEqual(v2["risk"], "Safe")
                self.assertEqual(v2["classification_source"], "v1_preserved")
                self.assertIn("safe_features", v2["investigation"])
                self.assertFalse(v2["investigation"]["source_verification"]["links_in_message_opened"])

    def test_v2_investigates_review_signals_without_changing_v1_risk(self):
        warning = "Never share your OTP with any recruiter. Genuine employers will not ask for it."
        early = (
            "Congratulations! You have been selected without an interview. "
            "Contact our HR representative on Telegram to complete your joining process."
        )
        warning_report = inspect(warning, rules_only=True, version="v2")
        early_report = inspect(early, rules_only=True, version="v2")
        self.assertEqual(warning_report["risk"], "Insufficient Evidence")
        self.assertFalse(warning_report["investigation"]["safe_features"]["credential_request_present"])
        self.assertEqual(early_report["risk"], inspect(early, rules_only=True, version="v1")["risk"])
        codes = {item["code"] for item in early_report["investigation"]["v2_review_signals"]}
        self.assertIn("selected_without_process", codes)
        self.assertIn("off_platform_joining", codes)
        self.assertNotEqual(early_report["risk"], "Safe")

    def test_v2_priority2_signals_stay_investigative(self):
        cases = {
            "task_recruitment": (
                "We are hiring remote associates to rate hotels and like product listings. "
                "Complete tasks to earn a daily commission."
            ),
            "fake_interview_channel": (
                "Your private video interview is confirmed. Complete identity-verification "
                "and submit your ID before the offer can be released."
            ),
            "remote_access_request": (
                "For the interview, install AnyDesk and enable screen sharing so we can complete verification."
            ),
            "document_harvesting": (
                "Before the interview, send a selfie with your Aadhaar and PAN card on this chat."
            ),
        }
        for expected, text in cases.items():
            with self.subTest(signal=expected):
                v1 = inspect(text, rules_only=True, version="v1")
                v2 = inspect(text, rules_only=True, version="v2")
                codes = {item["code"] for item in v2["investigation"]["v2_review_signals"]}
                self.assertIn(expected, codes)
                self.assertEqual(v2["risk"], v1["risk"])
                self.assertIn(v2["risk"], {"High Risk", "Insufficient Evidence"})
                self.assertNotEqual(v2["risk"], "Safe")
                self.assertEqual(v2["classification_source"], "v1_preserved")

        harmless = inspect(HARMLESS, rules_only=True, version="v2")
        harmless_codes = {item["code"] for item in harmless["investigation"]["v2_review_signals"]}
        self.assertEqual(harmless["risk"], "Insufficient Evidence")
        self.assertNotIn("fake_interview_channel", harmless_codes)
        self.assertNotIn("remote_access_request", harmless_codes)
        self.assertNotIn("document_harvesting", harmless_codes)
        self.assertNotIn("task_recruitment", harmless_codes)

        warning = inspect(
            "Never install AnyDesk or share Aadhaar with a recruiter.",
            rules_only=True,
            version="v2",
        )
        warning_codes = {item["code"] for item in warning["investigation"]["v2_review_signals"]}
        self.assertEqual(warning["risk"], "Insufficient Evidence")
        self.assertNotIn("remote_access_request", warning_codes)
        self.assertNotIn("document_harvesting", warning_codes)

        catalogue = {
            "fake_interview_channel": (
                "Join the video interview with our HR manager. After the discussion, complete "
                "the identity-verification exercise and submit a facial recording before the offer can be released."
            ),
            "task_recruitment": (
                "Hello! We are recruiting remote product optimization associates. The work involves "
                "reviewing product listings and helping improve online visibility. Flexible hours "
                "and daily performance-based earnings are available."
            ),
            "unverified_document_channel": (
                "Your employer has initiated an employment verification process. Please submit your "
                "previous salary slips, bank statements, identification documents and previous "
                "employer contact details to the verification department."
            ),
        }
        for expected, text in catalogue.items():
            with self.subTest(catalogue_signal=expected):
                v1 = inspect(text, rules_only=True, version="v1")
                v2 = inspect(text, rules_only=True, version="v2")
                codes = {item["code"] for item in v2["investigation"]["v2_review_signals"]}
                self.assertIn(expected, codes)
                self.assertEqual(v2["risk"], v1["risk"])
                self.assertEqual(v1["risk"], "Insufficient Evidence")
                self.assertNotIn("payment_request_present", codes)

        legit_interview = inspect(
            "Your interview is confirmed on the company's usual video platform. "
            "Join with the meeting link from the calendar invite sent after you applied.",
            rules_only=True,
            version="v2",
        )
        legit_codes = {item["code"] for item in legit_interview["investigation"]["v2_review_signals"]}
        self.assertEqual(legit_interview["risk"], "Insufficient Evidence")
        self.assertNotIn("fake_interview_channel", legit_codes)
        self.assertNotIn("remote_access_request", legit_codes)

        live = inspect(HARMLESS, rules_only=True)
        self.assertEqual(live["detector_version"], "v1")
        self.assertNotIn("v2_review_signals", live.get("investigation") or {})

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
