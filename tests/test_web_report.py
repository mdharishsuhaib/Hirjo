import json
import unittest
from unittest.mock import patch

from recruitshield.web import app


class WebWorkbenchTests(unittest.TestCase):
    def setUp(self):
        app.testing = True
        self.client = app.test_client()

    def test_index_is_the_offer_checker(self):
        with self.client.get("/") as res:
            self.assertEqual(res.status_code, 200)
            html = res.get_data(as_text=True)
            self.assertIn("Is this job offer real?", html)
            self.assertIn("Hirjo — Job offer checker", html)
            self.assertNotIn("RecruitShield", html)
            self.assertNotIn("Truth leaves a trace.", html)
            self.assertNotIn("Remove names, IDs, passwords and account numbers first.", html)
            self.assertNotIn("Reporting options in India", html)
            self.assertNotIn("data-example=", html)
            self.assertNotIn("2012–14", html)
            self.assertNotIn("RecruitShield flags warning signs. It can’t verify an employer.", html)
            self.assertNotIn("Evidence review", html)
            self.assertIn("Confirm the company yourself before you share documents or send money.", html)
            self.assertIn("Confirm the employer before you reply or pay.", html)
            self.assertIn("Private · Text is not stored", html)
            self.assertIn("Your text is not stored", html)
            self.assertNotIn("Stays on this device", html)
            self.assertNotIn("Your text stays local", html)
            self.assertNotIn("Onboarding fee", html)
            self.assertEqual(res.headers.get("Cache-Control"), "no-store")
            self.assertIn("default-src 'self'", res.headers.get("Content-Security-Policy", ""))

    @patch("recruitshield.detector.score", return_value={"model": "bigram", "uncalibrated_score": 0.72, "review_threshold": 0.48, "flagged_for_review": True})
    def test_inspect_and_export_all_formats(self, _score):
        res = self.client.post(
            "/api/inspect",
            json={"text": "Congratulations! Pay Rs 2500 refundable onboarding fee to hr@okaxis."},
        )
        self.assertEqual(res.status_code, 200)
        report = res.get_json()
        self.assertEqual(report["risk"], "High Risk")
        self.assertIn("rag", report)
        self.assertIn("graph", report)
        self.assertNotIn("hr@okaxis", json.dumps(report))

        for fmt, prefix in (("txt", b"Hirjo"), ("md", b"# Hirjo"), ("json", b"{"), ("pdf", b"%PDF")):
            exp = self.client.post("/api/report/export", json={"report": report, "format": fmt})
            self.assertEqual(exp.status_code, 200, msg=fmt)
            self.assertTrue(exp.data.startswith(prefix), msg=fmt)

    def test_origin_enforcement_and_pilot_feedback_validation(self):
        bad_origin = self.client.post(
            "/api/inspect",
            headers={"Origin": "https://evil.example"},
            json={"text": "Pay onboarding fee."},
        )
        self.assertEqual(bad_origin.status_code, 403)

        no_consent = self.client.post(
            "/api/pilot-feedback",
            json={"consent": False, "clarity_rating": 5, "usefulness_rating": 5, "trust_rating": 5},
        )
        self.assertEqual(no_consent.status_code, 400)

        ok_pilot = self.client.post(
            "/api/pilot-feedback",
            json={
                "consent": True,
                "clarity_rating": 5,
                "usefulness_rating": 4,
                "trust_rating": 5,
                "notes": "Contact me at alice@example.com",
            },
        )
        self.assertEqual(ok_pilot.status_code, 200)
        body = ok_pilot.get_json()
        self.assertTrue(body["consent_confirmed"])
        self.assertNotIn("alice@example.com", body["notes_redacted"])

    def test_benchmark_endpoint(self):
        res = self.client.get("/api/benchmark")
        self.assertEqual(res.status_code, 200)
        payload = res.get_json()
        self.assertIn("ablation", payload)
        self.assertIn("retrieval_ablation", payload["ablation"])

    def test_evidence_review_hides_hirjo_output(self):
        page = self.client.get("/evidence-review")
        self.assertEqual(page.status_code, 200)
        html = page.get_data(as_text=True)
        self.assertIn("Hirjo scores stay hidden", html)
        self.assertIn("suspicious label is not a confirmed fraud finding", html)
        inbox = self.client.get("/api/evidence/inbox")
        self.assertEqual(inbox.status_code, 200)
        payload = inbox.get_json()
        self.assertGreaterEqual(payload["status"]["collected_count"], 1)
        self.assertTrue(all(case["hirjo_output_hidden"] for case in payload["cases"]))
        self.assertTrue(all("risk" not in case for case in payload["cases"]))


if __name__ == "__main__":
    unittest.main()
