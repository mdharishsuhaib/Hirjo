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
        self.assertEqual(report["detector_version"], "v1")
        self.assertIn("v2_review_signals", report["investigation"])

        for fmt, prefix in (("txt", b"Hirjo"), ("md", b"# Hirjo"), ("json", b"{"), ("pdf", b"%PDF")):
            exp = self.client.post("/api/report/export", json={"report": report, "format": fmt})
            self.assertEqual(exp.status_code, 200, msg=fmt)
            self.assertTrue(exp.data.startswith(prefix), msg=fmt)
            if fmt in ("txt", "md"):
                self.assertIn(b"Employer authenticity: Unverified", exp.data)
                self.assertIn(b"Recruiter authority: Unverified", exp.data)
                self.assertIn(b"Vacancy authenticity: Unverified", exp.data)

    @patch("recruitshield.detector.score", return_value={"model": "bigram", "uncalibrated_score": 0.22, "review_threshold": 0.48, "flagged_for_review": False})
    def test_live_inspect_shows_priority2_signals_without_changing_v1_risk(self, _score):
        text = (
            "Hello! We are recruiting remote product optimization associates. "
            "The work involves reviewing product listings and helping improve online visibility. "
            "Flexible hours and daily performance-based earnings are available."
        )
        res = self.client.post("/api/inspect", json={"text": text})
        self.assertEqual(res.status_code, 200)
        report = res.get_json()
        codes = {item["code"] for item in report["investigation"]["v2_review_signals"]}
        self.assertEqual(report["detector_version"], "v1")
        self.assertEqual(report["risk"], "Insufficient Evidence")
        self.assertNotEqual(report["risk"], "Safe")
        self.assertIn("task_recruitment", codes)
        self.assertIn(report["status_label"], {"Elevated review signals", "Cannot confirm this offer"})

        exported = self.client.post("/api/report/export", json={"report": report, "format": "txt"})
        self.assertEqual(exported.status_code, 200)
        self.assertIn(b"Other warning signs", exported.data)
        self.assertIn(b"rating, liking or task work", exported.data)
        findings_block = exported.data.split(b"Other warning signs")[0]
        self.assertNotIn(b"task_earnings", findings_block)

    @patch("recruitshield.detector.score", return_value={"model": "bigram", "uncalibrated_score": 0.22, "review_threshold": 0.48, "flagged_for_review": False})
    def test_combined_report_covers_priority2_user_messages(self, _score):
        samples = {
            "task": (
                "We are hiring remote associates to rate hotels and like product listings. "
                "Complete tasks to earn a daily commission.",
                "task_recruitment",
                "Do not treat rating, liking or task work as a confirmed job",
            ),
            "interview": (
                "Your private video interview is confirmed. Complete identity-verification "
                "and submit your ID before the offer can be released.",
                "fake_interview_channel",
                "Confirm the interview through the employer's official careers page",
            ),
            "remote": (
                "Please enable remote desktop so we can complete the assessment on your computer.",
                "remote_access_request",
                "Do not install remote-access software or enable screen sharing",
            ),
            "documents": (
                "Before the interview, send a selfie with your Aadhaar and PAN card on this chat.",
                "document_harvesting",
                "Do not send Aadhaar, PAN, passport scans or facial recordings",
            ),
        }
        for name, (text, code, action_fragment) in samples.items():
            with self.subTest(sample=name):
                res = self.client.post("/api/inspect", json={"text": text})
                self.assertEqual(res.status_code, 200)
                report = res.get_json()
                investigation = report["investigation"]
                self.assertEqual(report["detector_version"], "v1")
                self.assertEqual(report["risk"], "Insufficient Evidence")
                self.assertNotEqual(report["risk"], "Safe")
                self.assertEqual(report["status_label"], "Elevated review signals")
                self.assertEqual(report["user_outcome"], "Verification Needed")
                self.assertIn("Independently verify", report["recommended_action"])
                self.assertFalse(investigation["employer_verified"])
                self.assertFalse(investigation["recruiter_verified"])
                self.assertFalse(investigation["opportunity_verified"])
                self.assertEqual(len(investigation["three_questions"]), 3)
                self.assertFalse(any(item["verified"] for item in investigation["three_questions"]))
                self.assertIn(code, {item["code"] for item in investigation["v2_review_signals"]})
                self.assertEqual(investigation["outcome"], "SUSPICIOUS")
                self.assertTrue(any(action_fragment in action for action in report["actions"]))
                self.assertTrue(any("Pause and confirm" in action for action in report["actions"]))
                self.assertEqual(report["evidence"], [])

                exported = self.client.post("/api/report/export", json={"report": report, "format": "md"})
                self.assertEqual(exported.status_code, 200)
                self.assertIn(b"Employer authenticity: Unverified", exported.data)
                self.assertIn(b"Recruiter authority: Unverified", exported.data)
                self.assertIn(b"Vacancy authenticity: Unverified", exported.data)
                self.assertIn(b"**Result:** `Verification Needed`", exported.data)
                self.assertIn(b"Independently verify the employer, recruiter and vacancy", exported.data)
                self.assertIn(b"## What was found", exported.data)
                self.assertIn(b"## Other warning signs", exported.data)
                self.assertNotIn(b"JF-0", exported.data)
                self.assertIn(b"No direct harmful recruitment demand matched", exported.data)
                self.assertTrue(investigation.get("categories"))
                self.assertTrue(all(item.get("label_only") for item in investigation["categories"]))
                self.assertFalse(any(item.get("changes_risk") for item in investigation["categories"]))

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
