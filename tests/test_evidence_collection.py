import unittest
from pathlib import Path

from recruitshield.evidence_collection import (
    inbox_status,
    load_batch2,
    load_inbox,
    promote_reviewed_cases,
    public_case,
    record_adjudication,
    record_review,
    review_queue_cases,
)
from recruitshield.evidence_validation import (
    AADHAAR_RE,
    EMAIL_RE,
    PAN_RE,
    PHONE_RE,
    UPI_RE,
)
from recruitshield.evidence_validation import evaluate_realworld, load_corpus


INBOX = Path(__file__).resolve().parents[1] / "recruitshield" / "knowledge" / "evidence_inbox.json"
CORPUS = Path(__file__).resolve().parents[1] / "recruitshield" / "knowledge" / "realworld_corpus.json"

REASON = "The public advisory describes a documented recruitment demand."
EVIDENCE = "The source page states that candidates were asked to pay money."


def _pending_case():
    return {
        "cases": [{
            "case_id": "RW-P-0099",
            "campaign_id": "campaign-test",
            "source_url": "https://example.gov/advisory",
            "publication_date": "2026-01-01",
            "retrieved_date": "2026-12-28",
            "redacted_text": "Pay a refundable onboarding fee to confirm the job.",
            "proposed_split": "holdout",
            "reviews": [],
        }]
    }


class EvidenceCollectionTests(unittest.TestCase):
    def test_collected_cases_are_pending_and_unscored(self):
        inbox = load_inbox(INBOX)
        self.assertGreaterEqual(len(inbox["cases"]), 1)
        self.assertTrue(all(case["is_synthetic"] is False for case in inbox["cases"]))
        self.assertTrue(all(case["source_url"].startswith("https://") for case in inbox["cases"]))
        self.assertTrue(all(not case.get("reviews") for case in inbox["cases"]))
        status = inbox_status(inbox)
        self.assertEqual(status["collected_count"], 14)
        corpus = load_corpus(CORPUS)
        self.assertEqual(len(corpus["cases"]), 14)
        report = evaluate_realworld(corpus)
        self.assertEqual(report["status"], "evaluated")
        self.assertTrue(report["separate_from_synthetic_benchmark"])
        self.assertIn("cannot support broad real-world performance claims", report["sample_size_note"])
        self.assertIn("not court-proven fraud findings", report["note"])

    def test_batch2_is_unlabelled_and_separate_from_scored_holdout(self):
        scored = load_inbox(INBOX)
        batch = load_batch2()
        scored_campaigns = {case["campaign_id"] for case in scored["cases"]}
        scored_ids = {case["case_id"] for case in scored["cases"]}
        self.assertEqual(len(batch["cases"]), 13)
        self.assertTrue(all(case["is_synthetic"] is False for case in batch["cases"]))
        self.assertTrue(all(not case.get("reviews") for case in batch["cases"]))
        self.assertTrue(all(case["source_url"].startswith("https://") for case in batch["cases"]))
        self.assertTrue(all(case["case_id"] not in scored_ids for case in batch["cases"]))
        self.assertTrue(all(case["campaign_id"] not in scored_campaigns for case in batch["cases"]))
        self.assertEqual(len({case["campaign_id"] for case in batch["cases"]}), 13)
        for case in batch["cases"]:
            text = case["redacted_text"]
            self.assertFalse(EMAIL_RE.search(text), case["case_id"])
            self.assertFalse(PHONE_RE.search(text), case["case_id"])
            self.assertFalse(UPI_RE.search(text), case["case_id"])
            self.assertFalse(PAN_RE.search(text), case["case_id"])
            self.assertFalse(AADHAAR_RE.search(text), case["case_id"])
            visible = public_case(case)
            self.assertTrue(visible["hirjo_output_hidden"])
            self.assertNotIn("risk", visible)
            self.assertNotIn("case_type", visible)
        self.assertEqual(len(review_queue_cases()), 27)
        self.assertEqual(len(load_corpus(CORPUS)["cases"]), 14)

    def test_public_case_hides_other_labels_and_hirjo_output(self):
        case = {
            "case_id": "RW-P-0099",
            "campaign_id": "campaign-test",
            "source_url": "https://example.gov/advisory",
            "publication_date": "2026-01-01",
            "retrieved_date": "2026-12-28",
            "redacted_text": "A public advisory describes a refundable fee demand.",
            "reviews": [{
                "reviewer_id": "reviewer-a",
                "label": "high_risk",
                "reasoning": REASON,
                "supporting_evidence": EVIDENCE,
            }],
        }
        visible = public_case(case, "reviewer-b")
        self.assertIsNone(visible["your_label"])
        self.assertEqual(visible["review_count"], 1)
        self.assertTrue(visible["hirjo_output_hidden"])
        self.assertTrue(visible["other_reviewer_hidden"])
        self.assertNotIn("reviews", visible)
        self.assertNotIn("risk", visible)
        self.assertNotIn("adjudication_packet", visible)

    def test_review_requires_reasoning_and_evidence(self):
        inbox = _pending_case()
        with self.assertRaises(ValueError):
            record_review("RW-P-0099", "reviewer-a", "high_risk", "short", EVIDENCE, inbox=inbox)

    def test_two_reviews_are_required_before_promotion(self):
        inbox = _pending_case()
        record_review("RW-P-0099", "reviewer-a", "high_risk", REASON, EVIDENCE, inbox=inbox)
        corpus = promote_reviewed_cases(inbox=inbox)
        self.assertEqual(corpus["cases"], [])
        record_review("RW-P-0099", "reviewer-b", "high_risk", REASON, EVIDENCE, inbox=inbox)
        corpus = promote_reviewed_cases(inbox=inbox)
        self.assertEqual(len(corpus["cases"]), 1)
        self.assertEqual(corpus["cases"][0]["adjudicated_label"], "high_risk")
        self.assertEqual(corpus["cases"][0]["split"], "holdout")

    def test_disagreement_waits_for_independent_adjudication(self):
        inbox = _pending_case()
        record_review("RW-P-0099", "reviewer-a", "high_risk", REASON, EVIDENCE, inbox=inbox)
        record_review("RW-P-0099", "reviewer-b", "suspicious", REASON, EVIDENCE, inbox=inbox)
        self.assertEqual(inbox_status(inbox)["awaiting_adjudication_count"], 1)
        self.assertEqual(promote_reviewed_cases(inbox=inbox)["cases"], [])
        packet = public_case(inbox["cases"][0], "reviewer-c")
        self.assertEqual(packet["adjudication_packet"]["labels"], ["high_risk", "suspicious"])
        self.assertTrue(packet["adjudication_packet"]["hirjo_output_hidden"])
        with self.assertRaises(ValueError):
            record_adjudication("RW-P-0099", "reviewer-a", "unresolved", REASON, inbox=inbox)
        record_adjudication("RW-P-0099", "reviewer-c", "unresolved", REASON, inbox=inbox)
        corpus = promote_reviewed_cases(inbox=inbox)
        self.assertEqual(corpus["cases"][0]["adjudicated_label"], "unresolved")

    def test_same_reviewer_cannot_label_twice(self):
        inbox = _pending_case()
        record_review("RW-P-0099", "reviewer-a", "high_risk", REASON, EVIDENCE, inbox=inbox)
        with self.assertRaises(ValueError):
            record_review("RW-P-0099", "reviewer-a", "suspicious", REASON, EVIDENCE, inbox=inbox)

    def test_review_notes_are_redacted(self):
        inbox = _pending_case()
        record_review(
            "RW-P-0099",
            "reviewer-a",
            "high_risk",
            "Contact recruiter@example.com about the documented fee demand.",
            EVIDENCE,
            inbox=inbox,
        )
        self.assertNotIn("recruiter@example.com", inbox["cases"][0]["reviews"][0]["reasoning"])


if __name__ == "__main__":
    unittest.main()
