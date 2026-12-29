import json
import unittest
from pathlib import Path

from recruitshield.evidence_validation import evaluate_realworld, load_corpus, validate_case, validate_corpus


CORPUS = Path(__file__).resolve().parents[1] / "recruitshield" / "knowledge" / "realworld_corpus.json"


def _case(**overrides):
    case = {
        "case_id": "RW-0001",
        "is_synthetic": False,
        "campaign_id": "campaign-a",
        "source_url": "https://example.gov/advisory",
        "publication_date": "2026-01-15",
        "retrieved_date": "2026-12-28",
        "redacted_text": "The public advisory describes a refundable onboarding fee demand.",
        "pii_removed": True,
        "reviewers": ["reviewer-a", "reviewer-b"],
        "reviewer_labels": ["high_risk", "high_risk"],
        "adjudicated_label": "high_risk",
        "split": "holdout",
    }
    case.update(overrides)
    return case


class EvidenceValidationTests(unittest.TestCase):
    def test_empty_corpus_stays_unscored(self):
        report = evaluate_realworld({"cases": []})
        self.assertIn(report["status"], {"not_collected", "collected_pending_review"})
        self.assertIsNone(report["metrics"])
        self.assertTrue(report["separate_from_synthetic_benchmark"])
        self.assertIn("Do not report synthetic metrics as real-world performance", report["note"])

    def test_shipped_corpus_is_reviewed_and_scored_separately(self):
        corpus = load_corpus(CORPUS)
        self.assertEqual(len(corpus["cases"]), 14)
        report = evaluate_realworld(corpus)
        self.assertEqual(report["status"], "evaluated")
        self.assertTrue(report["separate_from_synthetic_benchmark"])
        self.assertEqual(report["metrics"]["holdout"]["campaign_count"], 14)
        self.assertIn("cannot support broad real-world performance claims", report["sample_size_note"])
        self.assertIn("not a confirmed scam finding", report["signal_note"])

    def test_synthetic_case_is_rejected(self):
        errors = validate_case(_case(is_synthetic=True))
        self.assertTrue(any("synthetic" in error for error in errors))

    def test_personal_identifiers_are_rejected(self):
        errors = validate_case(_case(redacted_text="Contact recruiter@example.com about the fee."))
        self.assertTrue(any("personal identifiers" in error for error in errors))

    def test_single_reviewer_is_rejected(self):
        errors = validate_case(_case(reviewers=["reviewer-a"], reviewer_labels=["high_risk"]))
        self.assertTrue(any("two independent reviewers" in error for error in errors))

    def test_related_campaigns_cannot_cross_splits(self):
        corpus = {
            "cases": [
                _case(case_id="RW-0001", split="development"),
                _case(case_id="RW-0002", split="holdout"),
            ]
        }
        errors = validate_corpus(corpus)
        self.assertTrue(any("related campaign" in error for error in errors))
        report = evaluate_realworld(corpus)
        self.assertEqual(report["status"], "rejected")
        self.assertIsNone(report["metrics"])

    def test_valid_reviewed_cases_are_scored_separately(self):
        corpus = {
            "cases": [
                _case(
                    case_id="RW-0001",
                    campaign_id="campaign-fee",
                    redacted_text="Pay INR 2500 as a refundable onboarding fee to confirm your position.",
                    split="holdout",
                ),
                _case(
                    case_id="RW-0002",
                    campaign_id="campaign-legit",
                    redacted_text="Please attend a 90-minute take-home exercise before the interview.",
                    reviewer_labels=["legitimate", "legitimate"],
                    adjudicated_label="legitimate",
                    split="holdout",
                ),
            ]
        }
        report = evaluate_realworld(corpus)
        self.assertEqual(report["status"], "evaluated")
        self.assertTrue(report["separate_from_synthetic_benchmark"])
        self.assertEqual(report["metrics"]["holdout"]["campaign_count"], 2)
        self.assertEqual(report["metrics"]["holdout"]["high_risk_recall"], 1.0)
        self.assertEqual(report["metrics"]["holdout"]["legitimate_false_high_risk"], 0.0)
        self.assertEqual(report["metrics"]["holdout"]["suspicious_campaigns"], 0)
        self.assertIn("not a confirmed scam finding", report["signal_note"])


if __name__ == "__main__":
    unittest.main()
