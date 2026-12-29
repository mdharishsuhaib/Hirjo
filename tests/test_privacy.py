import json
import unittest

from recruitshield.detector import inspect
from recruitshield.privacy import extract_safe_features, redact_text
from recruitshield.report import export_dossier


class PrivacyTests(unittest.TestCase):
    def test_redacts_all_sensitive_identifier_classes(self):
        sample = (
            "Hi, send OTP 948271 and password Pass1234 to recruiter.scam@gmail.com, "
            "UPI payme@okaxis, phone +91 9876543210, PAN ABCDE1234F, "
            "Aadhaar 1234 5678 9012, Account No: 987654321012, link https://t.me/fakejob."
        )
        res = redact_text(sample)
        for token in (
            "948271", "Pass1234", "recruiter.scam@gmail.com", "payme@okaxis",
            "9876543210", "ABCDE1234F", "1234 5678 9012", "987654321012", "https://t.me/fakejob",
        ):
            self.assertNotIn(token, res.redacted_text)
        for marker in ("[SECRET]", "[EMAIL]", "[UPI_ID]", "[PHONE]", "[PAN_ID]", "[AADHAAR_ID]", "[ACCOUNT_NO]", "[URL]"):
            self.assertIn(marker, res.redacted_text)
        self.assertIn("free_webmail_contact", res.forensic_tags)
        self.assertIn("upi_handle_present", res.forensic_tags)
        self.assertIn("off_platform_messaging_link", res.forensic_tags)
        self.assertGreaterEqual(res.total_masked, 8)

    def test_safe_features_keep_domains_without_raw_identifiers(self):
        sample = (
            "Contact careers@company-example.com or https://careers-example.com/jobs. "
            "Pay Rs 2000 to UPI payme@okaxis."
        )
        features = extract_safe_features(sample)
        serialized = str(features)
        self.assertIn("company-example.com", features["email_domains"])
        self.assertIn("careers-example.com", features["url_hosts"])
        self.assertTrue(features["payment_handle_present"])
        self.assertTrue(features["payment_request_present"])
        self.assertIn("2000", features["amounts_requested"])
        self.assertNotIn("careers@company-example.com", serialized)
        self.assertNotIn("payme@okaxis", serialized)
        self.assertNotIn("https://careers-example.com/jobs", serialized)

    def test_full_pipeline_and_dossier_never_leak_raw_pii(self):
        raw = (
            "Congratulations! Pay Rs. 2500 refundable onboarding fee to scammer@okaxis.\n"
            "Send OTP 654321 and PAN ABCDE1234F to hr@example.org or +91 9000012345 via https://example.org."
        )
        report = inspect(raw, rules_only=True)
        self.assertEqual(report["risk"], "High Risk")
        codes = {item["code"] for item in report["evidence"]}
        self.assertIn("fee_request", codes)
        self.assertIn("secret_request", codes)

        serialized_report = json.dumps(report)
        for secret in ("scammer@okaxis", "654321", "ABCDE1234F", "example.org", "9000012345"):
            self.assertNotIn(secret, serialized_report)

        for fmt in ("txt", "md", "json"):
            payload, _, _ = export_dossier(report, fmt=fmt)
            decoded = payload.decode("utf-8")
            for secret in ("scammer@okaxis", "654321", "ABCDE1234F", "example.org", "9000012345"):
                self.assertNotIn(secret, decoded)


if __name__ == "__main__":
    unittest.main()
