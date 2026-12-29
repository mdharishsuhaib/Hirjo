import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import recruitshield.store as store
import recruitshield.web as web
from recruitshield.campaign_check import campaign_overlap_report


class SecurityAndStatusTests(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self._original_data = store.DATA_DIR
        self._original_backup = store.BACKUP_DIR
        root = Path(self._tmpdir.name)
        store.configure_paths(root / "data", root / "backups")
        store.init_store()
        web.app.testing = True
        web.app.config["SECRET_KEY"] = "test-secret"
        self.client = web.app.test_client()
        web._inspect_hits.clear()
        web._login_hits.clear()

    def tearDown(self):
        store.configure_paths(self._original_data, self._original_backup)
        self._tmpdir.cleanup()

    def test_health_and_status_do_not_claim_completion(self):
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.get_json()["detector_rules"], "frozen")
        self.assertEqual(health.get_json()["live_detector"], "v1")
        self.assertFalse(health.get_json()["v2_promoted"])
        status = self.client.get("/api/status")
        payload = status.get_json()
        self.assertEqual(payload["live_detector"], "v1")
        self.assertEqual(payload["detector_v2"], "Non-live")
        self.assertEqual(payload["priority2_signals"], "Live")
        self.assertEqual(payload["reviewer_labels_completed"], 28)
        self.assertEqual(payload["scored_realworld_cases"], 14)
        self.assertEqual(payload["realworld_performance"], "Preliminary holdout measurement")
        self.assertIn("not complete", payload["completion_note"].lower())
        monitor = self.client.get("/api/monitor")
        self.assertEqual(monitor.status_code, 200)
        monitor_payload = monitor.get_json()
        self.assertFalse(monitor_payload["stores_offer_text"])
        self.assertEqual(monitor_payload["detector_rules"], "frozen")
        page = self.client.get("/status")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Validation status", page.get_data(as_text=True))

    def test_review_requires_signed_in_reviewer(self):
        res = self.client.post(
            "/api/evidence/review",
            json={
                "case_id": "RW-P-0001",
                "label": "suspicious",
                "reasoning": "The public advisory describes a documented demand.",
                "supporting_evidence": "The source page describes the recruitment approach.",
            },
        )
        self.assertEqual(res.status_code, 401)

    def test_reviewer_login_and_wrong_passphrase(self):
        created = self.client.post(
            "/api/evidence/login",
            json={"reviewer_id": "reviewer-test-a", "passphrase": "local-pass-1"},
        )
        self.assertEqual(created.status_code, 200)
        self.assertTrue(created.get_json()["created"])
        inbox = self.client.get("/api/evidence/inbox")
        self.assertEqual(inbox.get_json()["signed_in_as"], "reviewer-test-a")
        self.client.post("/api/evidence/logout")
        signed_out = self.client.get("/api/evidence/inbox")
        self.assertIsNone(signed_out.get_json()["signed_in_as"])
        bad = self.client.post(
            "/api/evidence/login",
            json={"reviewer_id": "reviewer-test-a", "passphrase": "wrong-pass"},
        )
        self.assertEqual(bad.status_code, 400)

    def test_backup_requires_sign_in(self):
        denied = self.client.post("/api/evidence/backup")
        self.assertEqual(denied.status_code, 401)
        self.client.post(
            "/api/evidence/login",
            json={"reviewer_id": "reviewer-test-b", "passphrase": "local-pass-2"},
        )
        created = self.client.post("/api/evidence/backup")
        self.assertEqual(created.status_code, 200)
        payload = created.get_json()
        self.assertTrue(Path(payload["database_backup"]).exists())
        self.assertTrue(Path(payload["inbox_backup"]).exists())
        restored_inbox = Path(self._tmpdir.name) / "restored-inbox.json"
        restored_inbox.write_text("{}", encoding="utf-8")
        store.restore_store(Path(payload["database_backup"]), Path(payload["inbox_backup"]), restored_inbox)
        self.assertTrue(store.DB_PATH.exists())
        self.assertIn("RW-P-0001", restored_inbox.read_text(encoding="utf-8"))

    def test_campaigns_stay_together(self):
        report = campaign_overlap_report()
        self.assertGreaterEqual(report["campaign_count"], 1)
        self.assertTrue(report["ready_for_split_assignment"])
        self.assertEqual(report["overlap_errors"], [])

    def test_inspect_rate_limit(self):
        with patch.object(web, "_INSPECT_LIMIT", 1):
            first = self.client.post("/api/inspect", json={"text": "Please attend the interview on Monday."})
            second = self.client.post("/api/inspect", json={"text": "Please attend the interview on Monday."})
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)

    def test_security_headers_include_frame_deny(self):
        res = self.client.get("/")
        self.assertEqual(res.headers.get("X-Frame-Options"), "DENY")

    def test_public_pythonanywhere_host_is_accepted(self):
        res = self.client.get("/api/health", headers={"Host": "hirjo.pythonanywhere.com"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["status"], "ok")

    def test_unknown_host_is_rejected(self):
        res = self.client.get("/api/health", headers={"Host": "evil.example"})
        self.assertEqual(res.status_code, 400)

    def test_wsgi_entry_exports_the_flask_app(self):
        source = Path(__file__).resolve().parents[1].joinpath("wsgi.py").read_text(encoding="utf-8")
        self.assertIn("from recruitshield.web import app as application", source)
        self.assertIn('os.environ.setdefault("HIRJO_BEHIND_PROXY", "1")', source)


if __name__ == "__main__":
    unittest.main()
