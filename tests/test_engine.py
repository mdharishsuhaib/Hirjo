import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from recruitshield.dataset import Ad, normalize, split, template
from recruitshield.detector import MAX_CHARS, inspect, select_model
from recruitshield.fetch import check
from recruitshield.train import choose_threshold, metrics


class ProtocolTests(unittest.TestCase):
    def test_dataset_corruption_rejected(self):
        with self.assertRaises(ValueError):
            check(b"not the published dataset", "0" * 64)

    def test_grouping_is_deterministic_and_disjoint(self):
        ads = [Ad(i, f"role {chr(97 + i)}", i % 2) for i in range(26)]
        ads += [Ad(26, "ROLE A!!! 123", 1), Ad(27, "role a", 0)]
        parts = split(ads)
        self.assertEqual(parts, split(ads[::-1]))
        self.assertCountEqual([a for rows in parts.values() for a in rows], ads)
        owners = {}
        for name, rows in parts.items():
            for ad in rows:
                self.assertEqual(owners.setdefault(template(ad.text), name), name)
        self.assertEqual(len(owners), 26)
        prefix = "word " * 32
        self.assertEqual(template(prefix + "Delhi"), template(prefix + "Mumbai"))
        self.assertEqual(normalize("  ＡＤ\nOPEN   "), "ad open")

    def test_metrics_at_fixed_threshold(self):
        result = metrics([0, 1, 0, 1], [.1, .6, .7, .2], .6)
        for key in ("tp", "fp", "tn", "fn"):
            self.assertEqual(result[key], 1)
        for key in ("precision", "recall", "macro_f1"):
            self.assertAlmostEqual(result[key], .5)
        # The positives appear at ranks 2 and 3, independent of the threshold.
        self.assertAlmostEqual(result["average_precision"], (1 / 2 + 2 / 3) / 2)

    def test_threshold_tie_prefers_higher_threshold(self):
        # Both one correct alert and four alerts give F1 = 2/3.
        self.assertAlmostEqual(choose_threshold([1, 0, 0, 1], [.9, .8, .7, .6]), .9)

    def test_model_selection_never_uses_test_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(FileNotFoundError):
                select_model(root)
            for arm, val in (("unigram", .8), ("bert", .4)):
                (root / arm).mkdir()
                report = {"arm": arm, "split_sha256": "same",
                          "validation": {"average_precision": val},
                          "test": {"average_precision": 1 - val}}
                (root / arm / "metrics.json").write_text(json.dumps(report))
            self.assertEqual(select_model(root)["arm"], "unigram")
            report["split_sha256"] = "different"
            (root / "bert" / "metrics.json").write_text(json.dumps(report))
            with self.assertRaises(ValueError):
                select_model(root)


class TriageTests(unittest.TestCase):
    def test_fee_request(self):
        for sentence in ("Pay ₹2,500 as a refundable onboarding fee to confirm your position.",
                         "Registration fee is mandatory.", "Pay Rs. 300.50 for a training fee.",
                         "Please transfer a security deposit."):
            with self.subTest(sentence=sentence):
                result = inspect("Congratulations!\n" + sentence, rules_only=True)
                self.assertEqual(result["risk"], "High Risk")
                self.assertEqual(result["evidence"][0]["line"], 2)
                self.assertEqual(result["evidence"][0]["code"], "fee_request")

    def test_negations_and_mentions_are_not_demands(self):
        for text in ("We never ask candidates to pay registration fees.",
                     "Do not send us your OTP.", "No onboarding fee is required.",
                     "Security deposit policy.", "We will send you an OTP."):
            with self.subTest(text=text):
                self.assertEqual(inspect(text, rules_only=True)["risk"], "Insufficient Evidence")

    def test_does_not_echo_identifiers(self):
        text = "Send your OTP 654321 to hr@example.org or +91 9000012345 via https://example.org."
        report = inspect(text, rules_only=True)
        self.assertEqual(report["evidence"][0]["code"], "secret_request")
        self.assertEqual(report["contact_counts"], {"email": 1, "phone_like": 1, "url": 1})
        for private in ("654321", "example.org", "9000012345"):
            self.assertNotIn(private, json.dumps(report))

    @patch("recruitshield.detector.score")
    def test_score_does_not_certify_or_accuse(self, score):
        ad = "The software internship will run for six months and includes support from a mentor."
        for flag in (False, True):
            score.return_value = {"flagged_for_review": flag}
            report = inspect(ad)
            self.assertEqual(report["risk"], "Insufficient Evidence")
            self.assertEqual(report["ranking"]["flagged_for_review"], flag)
        score.return_value = {"flagged_for_review": False}
        self.assertEqual(inspect(ad + " Pay the onboarding fee.")["risk"], "High Risk")

    @patch("recruitshield.detector.score")
    def test_sparse_input_abstains_without_loading_model(self, score):
        for text in ("hr@example.org", "https://example.org/jobs", "नौकरी का प्रस्ताव"):
            report = inspect(text)
            self.assertEqual(report["risk"], "Insufficient Evidence")
            self.assertIsNone(report["ranking"])
        score.assert_not_called()

    def test_input_bounds(self):
        for text in ("  \n", "a" * (MAX_CHARS + 1)):
            with self.assertRaises(ValueError):
                inspect(text)


if __name__ == "__main__":
    unittest.main()
