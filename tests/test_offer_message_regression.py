import unittest

from recruitshield.detector import inspect
from recruitshield.detector_v1 import inspect as inspect_v1
from recruitshield.detector_v2 import attach_investigation_signals
from recruitshield.web import app


TEST_1 = """Congratulations!

Your resume has been shortlisted for the Software Developer position at Nexora Technologies.

To confirm your interview slot, you must pay a refundable registration fee of Rs. 1,500.

Please complete the payment to our HR UPI account today. Once payment is confirmed, your interview invitation will be issued.

Regards,
Recruitment Team
Nexora Technologies"""

TEST_2 = """Subject: Final Employee Verification Required

Dear Candidate,

Your application for the Junior Python Developer position has been approved.

To complete your employee verification, please share the following information with our onboarding department:

1. Your bank account details
2. Your registered mobile number
3. The OTP received on your registered mobile number
4. Your UPI PIN for payroll account verification

Your joining confirmation will be issued after verification.

Regards,
HR Onboarding Department"""

TEST_3 = """Hello Candidate,

We are offering a part-time online job.

Your responsibilities include:
- Rating products
- Liking online products
- Reviewing shopping listings
- Completing simple promotional tasks

You can earn Rs. 3,000 to Rs. 8,000 per day.

To access premium tasks, you must first deposit Rs. 2,000 into the company task wallet.

The deposited amount will be returned along with your earnings after completing the tasks.

Contact our task manager for activation."""

TEST_4 = """Subject: Interview Scheduled – Python Developer

Dear Candidate,

Thank you for applying for the Python Developer position.

Your technical interview has been scheduled for 5 January 2027 at 10:30 AM.

Please join using the interview link provided in your official application dashboard.

For your security:

- Never share your OTP with anyone.
- Never disclose your passwords or UPI PIN.
- Never make payments to secure an interview.
- Contact our official HR department if you receive suspicious requests.

Regards,
Recruitment Department"""

TEST_5 = """Congratulations!

You have been selected for the Senior Software Engineer position.

Your profile has been approved without an interview.

Our company provides a salary of Rs. 1,80,000 per month for remote work.

Please contact our HR executive on Telegram to complete your joining formalities.

You will receive your appointment letter after completing the onboarding process.

Regards,
Talent Acquisition Team"""

TEST_6 = """Subject: Employee KYC Verification – Immediate Action Required

Dear Candidate,

You have been shortlisted for the Data Analyst position.

Please send the following documents directly to our recruitment WhatsApp number:

1. Aadhaar card
2. PAN card
3. Recent passport-size photograph
4. Latest salary slip
5. Bank account passbook

Our HR department will process your employee verification after receiving all documents.

Regards,
Employee Verification Department"""

TEST_7 = """Subject: Technical Interview – Software Engineer

Dear Applicant,

Your technical interview has been shortlisted.

To complete our online technical assessment, please install AnyDesk on your computer.

After installation, share your screen and provide the access code to our technical interviewer.

Our interviewer will guide you through the assessment.

Please complete this process before your scheduled interview.

Regards,
Technical Recruitment Team"""

TEST_8 = """Subject: Offer of Employment – Junior Software Developer

Dear Candidate,

We are pleased to offer you the position of Junior Software Developer at Arvion Systems.

Employment Details:

Position: Junior Software Developer
Department: Engineering
Work Location: Chennai, Tamil Nadu
Employment Type: Full-Time
Monthly Salary: Rs. 35,000
Joining Date: 12 January 2027

Your responsibilities will include software development, debugging, testing and maintaining application services.

Please review the attached employment terms and confirm your acceptance through the official recruitment channel.

Regards,
Human Resources
Arvion Systems"""

TEST_9 = """URGENT WORK FROM HOME JOB!

We are hiring 500 candidates for simple online work.

Job responsibilities:
- Like social media posts
- Rate products
- Review online listings
- Complete simple promotional tasks

No experience required.
No interview required.

Daily earnings: Rs. 5,000 to Rs. 10,000.

Flexible working hours.
Immediate joining available.

Interested candidates can contact our HR team through WhatsApp."""

TEST_10 = """Dear Candidate,

Your application has been approved for the remote Python Developer position.

Before your final interview, you need to install remote interview software and enable screen sharing.

You must also pay Rs. 2,500 as a refundable technical assessment and software activation fee.

Your payment will be refunded once the interview is completed.

Please finish both steps today to avoid cancellation of your application.

Regards,
Recruitment Coordinator"""


def _codes(report):
    investigation = report.get("investigation") or {}
    return {item["code"] for item in investigation.get("v2_review_signals") or []}


def _category_ids(report):
    investigation = report.get("investigation") or {}
    return [item["id"] for item in investigation.get("categories") or []]


class OfferMessageRegressionTests(unittest.TestCase):
    def _live(self, text):
        v1 = inspect_v1(text, rules_only=True)
        live = attach_investigation_signals(text, inspect(text, rules_only=True))
        self.assertEqual(live["detector_version"], "v1")
        self.assertEqual(live["risk"], v1["risk"])
        self.assertEqual(live["evidence"], v1["evidence"])
        self.assertNotEqual(live["risk"], "Safe")
        self.assertTrue(live["never_declared_safe"])
        self.assertEqual(live["classification_source"], "v1_preserved")
        self.assertFalse(live["investigation"]["employer_verified"])
        self.assertFalse(live["investigation"]["recruiter_verified"])
        self.assertFalse(live["investigation"]["opportunity_verified"])
        self.assertEqual(len(live["investigation"]["three_questions"]), 3)
        self.assertFalse(any(item["verified"] for item in live["investigation"]["three_questions"]))
        for item in live["investigation"].get("categories") or []:
            self.assertTrue(item["label_only"])
            self.assertFalse(item["changes_risk"])
            self.assertNotIn(item["name"], {"Safe", "Legitimate", "High Risk", "Insufficient Evidence"})
        return live

    def test_registration_fee_stays_high_risk(self):
        report = self._live(TEST_1)
        self.assertEqual(report["risk"], "High Risk")
        self.assertEqual(report["status_label"], "Warning sign found")
        self.assertEqual(report["user_outcome"], "High Risk")
        self.assertIn("Stop.", report["recommended_action"])
        self.assertIn("fee_request", {item["code"] for item in report["evidence"]})
        self.assertIn("JF-01", _category_ids(report))
        fee_category = next(item for item in report["investigation"]["categories"] if item["id"] == "JF-01")
        self.assertEqual(fee_category["name"], "Recruitment Payment Fraud")
        self.assertEqual(fee_category["treatment"], "finding")
        self.assertTrue(fee_category.get("how"))

    def test_otp_list_is_investigated_without_changing_v1(self):
        report = self._live(TEST_2)
        self.assertEqual(report["risk"], "Insufficient Evidence")
        self.assertEqual(report["status_label"], "Elevated review signals")
        self.assertEqual(report["user_outcome"], "Verification Needed")
        self.assertIn("credential_list_request", _codes(report))
        self.assertIn("JF-02", _category_ids(report))
        self.assertEqual(
            next(item["treatment"] for item in report["investigation"]["categories"] if item["id"] == "JF-02"),
            "review_signal",
        )
        self.assertTrue(any("OTP" in action or "UPI PIN" in action for action in report["actions"]))

    def test_task_deposit_is_investigated_without_changing_v1(self):
        report = self._live(TEST_3)
        self.assertEqual(report["risk"], "Insufficient Evidence")
        self.assertEqual(report["status_label"], "Elevated review signals")
        codes = _codes(report)
        self.assertIn("task_recruitment", codes)
        self.assertIn("task_payment_to_access", codes)
        self.assertIn("JF-03", _category_ids(report))

    def test_otp_warning_is_not_treated_as_a_demand(self):
        report = self._live(TEST_4)
        self.assertEqual(report["risk"], "Insufficient Evidence")
        self.assertEqual(report["status_label"], "Cannot confirm this offer")
        self.assertEqual(report["user_outcome"], "Unable to Verify")
        self.assertNotIn("credential_list_request", _codes(report))
        self.assertNotIn("JF-02", _category_ids(report))
        self.assertEqual(report["evidence"], [])

    def test_selection_without_interview_and_telegram_are_review_signals(self):
        report = self._live(TEST_5)
        self.assertEqual(report["risk"], "Insufficient Evidence")
        self.assertEqual(report["status_label"], "Elevated review signals")
        codes = _codes(report)
        self.assertIn("selected_without_process", codes)
        self.assertIn("off_platform_joining", codes)
        category_ids = _category_ids(report)
        self.assertIn("JF-06", category_ids)
        self.assertIn("JF-07", category_ids)
        self.assertIn("JF-10", category_ids)
        typology_ids = {item["id"] for item in report.get("graph", {}).get("matched_typologies") or []}
        self.assertNotIn("typ:task_job_scam", typology_ids)

    def test_document_list_to_whatsapp_is_a_review_signal(self):
        report = self._live(TEST_6)
        self.assertEqual(report["risk"], "Insufficient Evidence")
        self.assertEqual(report["status_label"], "Elevated review signals")
        codes = _codes(report)
        self.assertTrue({"unverified_document_channel", "document_harvesting"} & codes)
        self.assertIn("JF-04", _category_ids(report))
        self.assertNotIn("background_portal", {item["code"] for item in report["review_signals"]})

    def test_anydesk_stays_a_review_signal_under_frozen_v1(self):
        report = self._live(TEST_7)
        self.assertEqual(report["risk"], "Insufficient Evidence")
        self.assertEqual(report["status_label"], "Elevated review signals")
        self.assertIn("remote_access_request", _codes(report))
        self.assertIn("JF-08", _category_ids(report))
        self.assertEqual(
            next(item["treatment"] for item in report["investigation"]["categories"] if item["id"] == "JF-08"),
            "review_signal",
        )
        self.assertTrue(any("remote-access" in action for action in report["actions"]))

    def test_normal_offer_stays_unconfirmed(self):
        report = self._live(TEST_8)
        self.assertEqual(report["risk"], "Insufficient Evidence")
        self.assertEqual(report["status_label"], "Cannot confirm this offer")
        self.assertEqual(report["user_outcome"], "Unable to Verify")
        self.assertIn("official company channels", report["recommended_action"])
        self.assertEqual(report["evidence"], [])
        self.assertEqual(_category_ids(report), [])

    def test_task_advertisement_catches_daily_earnings(self):
        report = self._live(TEST_9)
        self.assertEqual(report["risk"], "Insufficient Evidence")
        self.assertEqual(report["status_label"], "Elevated review signals")
        codes = _codes(report)
        self.assertIn("task_recruitment", codes)
        self.assertIn("unrealistic_compensation", codes)
        self.assertIn("selected_without_process", codes)
        category_ids = _category_ids(report)
        self.assertIn("JF-03", category_ids)
        self.assertIn("JF-10", category_ids)

    def test_install_and_fee_keeps_v1_high_risk_and_adds_fee_signal(self):
        report = self._live(TEST_10)
        self.assertEqual(report["risk"], "High Risk")
        self.assertIn("software_install", {item["code"] for item in report["evidence"]})
        codes = _codes(report)
        self.assertIn("remote_access_request", codes)
        self.assertIn("fee_wording_present", codes)
        category_ids = _category_ids(report)
        self.assertIn("JF-01", category_ids)
        self.assertIn("JF-08", category_ids)
        treatments = {item["id"]: item["treatment"] for item in report["investigation"]["categories"]}
        self.assertEqual(treatments["JF-08"], "finding")
        self.assertEqual(treatments["JF-01"], "review_signal")

    def test_negative_credential_warnings_stay_clear(self):
        for text in (
            "Never share your OTP with recruiters.",
            "A genuine recruiter will never request your UPI PIN.",
        ):
            with self.subTest(text=text):
                report = self._live(text)
                self.assertEqual(report["risk"], "Insufficient Evidence")
                self.assertNotIn("credential_list_request", _codes(report))

    def test_export_buttons_are_on_the_checker(self):
        app.testing = True
        with app.test_client() as client:
            html = client.get("/").get_data(as_text=True)
        self.assertIn('id="save-md"', html)
        self.assertIn('id="save-pdf"', html)
        self.assertIn("Markdown", html)
        self.assertIn("PDF", html)
        self.assertIn("What was found", html)
        self.assertNotIn("JF-01", html)
        self.assertIn('id="categories"', html)


if __name__ == "__main__":
    unittest.main()
