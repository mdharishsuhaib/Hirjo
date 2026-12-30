"""Investigation labels for the live report. These are not extra verdicts."""

from __future__ import annotations

CATEGORIES = (
    {
        "id": "JF-01",
        "name": "Recruitment Payment Fraud",
        "recognises": "Registration, interview, training, deposit, and job-security payments",
    },
    {
        "id": "JF-02",
        "name": "Credential and Account Theft",
        "recognises": "OTP, UPI PIN, password, banking credentials, account access",
    },
    {
        "id": "JF-03",
        "name": "Task and Commission Scams",
        "recognises": "Rating, liking, reviewing, task unlocking, wallet recharge, pay-to-withdraw",
    },
    {
        "id": "JF-04",
        "name": "Identity and Document Harvesting",
        "recognises": "Aadhaar, PAN, passport, selfie, salary slip, KYC pack",
    },
    {
        "id": "JF-05",
        "name": "Employer Impersonation",
        "recognises": "Copied company identity, lookalike domain, unauthorised brand use",
    },
    {
        "id": "JF-06",
        "name": "Recruiter Impersonation",
        "recognises": "Fake HR, unauthorised recruiter, unverifiable sender",
    },
    {
        "id": "JF-07",
        "name": "Fake Vacancy and Offer",
        "recognises": "Non-existent vacancy, fabricated offer, false selection",
    },
    {
        "id": "JF-08",
        "name": "Remote Access and Software Abuse",
        "recognises": "AnyDesk, TeamViewer, screen sharing, suspicious interview software",
    },
    {
        "id": "JF-09",
        "name": "Malicious Links and Attachments",
        "recognises": "Fake portals, credential links, suspicious downloads",
    },
    {
        "id": "JF-10",
        "name": "Deceptive Recruitment Practices",
        "recognises": "Unrealistic pay, guaranteed selection, urgency, unusual process",
    },
)

CATEGORY_BY_ID = {item["id"]: item for item in CATEGORIES}

# Frozen V1 findings and investigation signals map onto labels only.
CODE_TO_CATEGORIES = {
    "fee_request": ("JF-01",),
    "upi_payment": ("JF-01",),
    "tanglish_fee": ("JF-01",),
    "personal_account_transfer": ("JF-01",),
    "qr_payment": ("JF-01",),
    "equipment_check": ("JF-01",),
    "hidden_fee_language": ("JF-01",),
    "fee_wording_present": ("JF-01",),
    "payment_request_present": ("JF-01",),
    "money_mule": ("JF-01", "JF-10"),
    "secret_request": ("JF-02",),
    "credential_theft": ("JF-02",),
    "credential_list_request": ("JF-02",),
    "task_recruitment": ("JF-03",),
    "task_earnings": ("JF-03",),
    "task_earnings_unlock": ("JF-03",),
    "task_payment_to_access": ("JF-03",),
    "task_unlock_deposit": ("JF-03",),
    "identity_document_request": ("JF-04",),
    "biometric_request": ("JF-04",),
    "document_harvesting": ("JF-04",),
    "unverified_document_channel": ("JF-04",),
    "passport_surrender": ("JF-04",),
    "lookalike_domain": ("JF-05", "JF-09"),
    "government_branding": ("JF-05",),
    "multi_employer_link": ("JF-05",),
    "claimed_hr_authority": ("JF-06",),
    "off_platform_joining": ("JF-06",),
    "off_platform_move": ("JF-06",),
    "channel_control": ("JF-06",),
    "unverified_contact_channel": ("JF-06",),
    "unlisted_shortlist": ("JF-06", "JF-07"),
    "selected_without_process": ("JF-07", "JF-10"),
    "offer_letter_claim": ("JF-07",),
    "fake_interview_channel": ("JF-07", "JF-10"),
    "overseas_placement": ("JF-07", "JF-10"),
    "software_install": ("JF-08",),
    "remote_access_request": ("JF-08",),
    "background_portal": ("JF-09",),
    "qr_present": ("JF-09",),
    "unrealistic_compensation": ("JF-10",),
    "immediate_joining_ad": ("JF-10",),
    "assessment_scope": ("JF-10",),
    "reshipping": ("JF-10",),
}

FINDING_NOTE = "A harmful demand of this type was found in the submitted message."
REVIEW_NOTE = "This type of concern was found and needs review. It does not by itself change the main result."


def _reason_map(report: dict) -> dict[str, str]:
    reasons: dict[str, str] = {}
    investigation = report.get("investigation") or {}
    buckets = (
        report.get("evidence") or [],
        report.get("review_signals") or [],
        investigation.get("v2_review_signals") or [],
    )
    for bucket in buckets:
        for item in bucket:
            code = item.get("code")
            reason = item.get("reason")
            if code and reason and code not in reasons:
                reasons[code] = reason
    return reasons


def identify_categories(report: dict) -> list[dict]:
    """Return identified labels from findings and investigation signals."""
    finding_codes = {item.get("code") for item in report.get("evidence") or [] if item.get("code")}
    review_codes = {item.get("code") for item in report.get("review_signals") or [] if item.get("code")}
    investigation = report.get("investigation") or {}
    review_codes.update(
        item.get("code") for item in investigation.get("v2_review_signals") or [] if item.get("code")
    )
    reasons = _reason_map(report)

    matched: dict[str, dict] = {}
    for code in finding_codes | review_codes:
        for category_id in CODE_TO_CATEGORIES.get(code, ()):
            entry = matched.setdefault(
                category_id,
                {
                    "id": category_id,
                    "name": CATEGORY_BY_ID[category_id]["name"],
                    "recognises": CATEGORY_BY_ID[category_id]["recognises"],
                    "sources": [],
                    "treatment": "review_signal",
                    "label_only": True,
                    "changes_risk": False,
                },
            )
            if code not in entry["sources"]:
                entry["sources"].append(code)
            if code in finding_codes:
                entry["treatment"] = "finding"

    identified = []
    for category in CATEGORIES:
        entry = matched.get(category["id"])
        if not entry:
            continue
        entry["sources"] = sorted(entry["sources"])
        entry["how"] = [reasons[code] for code in entry["sources"] if code in reasons]
        entry["found"] = entry["recognises"]
        entry["note"] = FINDING_NOTE if entry["treatment"] == "finding" else REVIEW_NOTE
        identified.append(entry)
    return identified
