"""Threat-catalogue matching for recruitment messages that can look genuine."""

from __future__ import annotations

import json
import re
from pathlib import Path

CATALOGUE_PATH = Path(__file__).resolve().parent / "knowledge" / "threat_catalogue.json"

DISCLAIMER = re.compile(
    r"\b(?:never|no|don['’]t|do not|doesn['’]t|won['’]t)\b.{0,48}\b(?:pay|fee|otp|password|install|deposit|send)\b",
    re.IGNORECASE,
)

HIGH_RISK_RULES = (
    (
        "fee_request",
        re.compile(
            r"\b(?:mandatory|required|compulsory)\b.{0,80}\b(?:certification|training|course|joining[- ]kit|background[- ]verification|onboarding)\b.{0,40}\b(?:fee|charge|payment|pay|deposit)\b"
            r"|\b(?:certification|training|joining[- ]kit|background[- ]verification|processing|laptop)\s+(?:fee|charge|charges|deposit)\b"
            r"|\bpay\b.{0,40}\b(?:to unlock|to withdraw|to release)\b.{0,30}\b(?:earnings|tasks?|salary)\b"
            r"|\b(?:pay|remit|send)\b.{0,40}\b(?:joining[- ]kit|laptop|processing)\s+(?:charge|fee|deposit)\b",
            re.IGNORECASE,
        ),
        "The message ties a certification, kit, verification, laptop or task unlock to a payment.",
    ),
    (
        "software_install",
        re.compile(
            r"\b(?:install|download)\b.{0,40}\b(?:attached|application|software|client|apk|exe)\b"
            r"|\benable\s+(?:screen[- ]sharing|remote[- ]access|anydesk|teamviewer)\b",
            re.IGNORECASE,
        ),
        "The message asks the candidate to install software or enable remote access.",
    ),
    (
        "money_mule",
        re.compile(
            r"\b(?:receive|accept)\b.{0,40}\b(?:funds|money|payments?)\b.{0,50}\b(?:personal|your)\s+(?:bank\s+)?account\b"
            r"|\b(?:receive|accept)\b.{0,50}\bpersonal bank account\b"
            r"|\btransfer\b.{0,30}\b(?:onwards|to (?:another|third[- ]party))\b",
            re.IGNORECASE,
        ),
        "The message asks the candidate to receive or forward money through a personal account.",
    ),
    (
        "equipment_check",
        re.compile(
            r"\b(?:deposit|cash)\b.{0,30}\b(?:cheque|check|reimbursement)\b"
            r"|\bpurchase\b.{0,40}\b(?:approved|designated|nominated)\s+vendor\b",
            re.IGNORECASE,
        ),
        "The message asks the candidate to deposit a reimbursement instrument or buy from a nominated vendor.",
    ),
    (
        "qr_payment",
        re.compile(
            r"\bscan\b.{0,20}\bqr\b.{0,50}\b(?:pay|payment|upi|pin|fee|deposit)\b"
            r"|\bqr code\b.{0,40}\b(?:upi payment|payment)\b",
            re.IGNORECASE,
        ),
        "The message asks the candidate to scan a QR code as part of payment or confirmation.",
    ),
    (
        "passport_surrender",
        re.compile(
            r"\b(?:surrender|submit|hand over|retain)\b.{0,30}\b(?:original\s+)?passport\b",
            re.IGNORECASE,
        ),
        "The message asks the candidate to surrender or hand over a passport.",
    ),
    (
        "credential_theft",
        re.compile(
            r"\b(?:sign in|log in|login)\b.{0,40}\b(?:email password|password|otp|one[- ]time)\b"
            r"|\benter\b.{0,20}\b(?:email password|otp|upi pin)\b"
            r"|\botp\b.{0,20}\b(?:share|pannunga)\b",
            re.IGNORECASE,
        ),
        "The message asks the candidate to enter a password, OTP or UPI PIN.",
    ),
    (
        "personal_account_transfer",
        re.compile(
            r"\b(?:transfer|send|pay)\b.{0,50}\bpersonal account\b",
            re.IGNORECASE,
        ),
        "The message asks the candidate to send money to a personal account.",
    ),
    (
        "task_unlock_deposit",
        re.compile(
            r"\b(?:deposit|pay)\b.{0,40}\b(?:unlock|withdraw)\b.{0,30}\b(?:task|earnings|tier)\b"
            r"|\bpay\b.{0,30}\bunlock withdrawal\b",
            re.IGNORECASE,
        ),
        "The message asks for a deposit to unlock tasks or withdraw displayed earnings.",
    ),
    (
        "tanglish_fee",
        re.compile(
            r"\b(?:registration|onboarding|training)\s+fee\b.{0,24}\b(?:kattanum|kattunga|pay pannunga)\b",
            re.IGNORECASE,
        ),
        "The message asks for a recruitment fee in mixed-language wording.",
    ),
    (
        "upi_payment",
        re.compile(
            r"\b(?:pay|send|transfer|collect|payment)\b.{0,60}\b(?:upi|coordinator)\b"
            r"|\bjoining payment\b",
            re.IGNORECASE,
        ),
        "The message asks the candidate to pay or send money to a UPI recipient.",
    ),
)

REVIEW_RULES = (
    (
        "off_platform_move",
        re.compile(
            r"\b(?:private interview channel|continue (?:the application )?through|move (?:directly )?to)\b"
            r"|\b(?:whatsapp|telegram)\b.{0,30}\b(?:only|instead|private channel)\b",
            re.IGNORECASE,
        ),
        "The message moves the hiring conversation to a private or off-platform channel.",
    ),
    (
        "lookalike_domain",
        re.compile(
            r"\b[\w.+-]+@[\w-]*(?:careers|jobs|recruit|hiring)[\w-]*\.[a-z]{2,}\b"
            r"|\b(?:northstar-careers|candidate-portal|recruitment-verify)\b",
            re.IGNORECASE,
        ),
        "The contact uses a careers-style or lookalike domain that still needs independent checking.",
    ),
    (
        "hidden_fee_language",
        re.compile(
            r"\bmandatory\b.{0,60}\b(?:certification|training programme|training program|joining[- ]kit|background[- ]verification)\b",
            re.IGNORECASE,
        ),
        "The message describes a mandatory certification, kit or verification step after selection.",
    ),
    (
        "identity_document_request",
        re.compile(
            r"\b(?:aadhaar|aadhar|pan(?:\s+card)?|passport|bank statement|salary slips?)\b",
            re.IGNORECASE,
        ),
        "The message asks for identity or financial documents.",
    ),
    (
        "biometric_request",
        re.compile(
            r"\b(?:facial|biometric|face)\b.{0,30}\b(?:recording|verification|scan|video)\b",
            re.IGNORECASE,
        ),
        "The message asks for a facial or biometric recording.",
    ),
    (
        "assessment_scope",
        re.compile(
            r"\b(?:fully functional|complete (?:customer|product)|production repository|real customer data)\b",
            re.IGNORECASE,
        ),
        "The assessment scope looks closer to unpaid product work than a bounded test.",
    ),
    (
        "task_earnings",
        re.compile(
            r"\b(?:product optimization|review(?:ing)? product listings|task tier|daily performance-based earnings)\b",
            re.IGNORECASE,
        ),
        "The message describes task or rating work with platform-controlled earnings.",
    ),
    (
        "reshipping",
        re.compile(
            r"\b(?:receive parcels|relabel packages|forward them|reship)\b",
            re.IGNORECASE,
        ),
        "The message describes receiving and forwarding parcels from home.",
    ),
    (
        "government_branding",
        re.compile(
            r"\b(?:national career service|national employment|government of india)\b",
            re.IGNORECASE,
        ),
        "The message claims a government recruitment programme.",
    ),
    (
        "qr_present",
        re.compile(r"\bqr code\b", re.IGNORECASE),
        "The message asks the candidate to scan a QR code.",
    ),
    (
        "overseas_placement",
        re.compile(
            r"\b(?:overseas|abroad|international placement|europe|middle east)\b.{0,40}\b(?:accommodation|travel|joining)\b",
            re.IGNORECASE,
        ),
        "The message offers overseas placement with travel or accommodation claims.",
    ),
    (
        "unlisted_shortlist",
        re.compile(
            r"\b(?:not publicly listed|talent identification|shortlisted through)\b",
            re.IGNORECASE,
        ),
        "The message describes an unlisted shortlist that the employer has not confirmed.",
    ),
    (
        "offer_letter_claim",
        re.compile(
            r"\b(?:offer letter|offer pdf|offer is ready|attached letter|employee identification|hr signature|confirm only with the sender|confirm only through this message|do not contact hr)\b",
            re.IGNORECASE,
        ),
        "The message relies on an offer letter or employee identifier that has not been independently confirmed.",
    ),
    (
        "channel_control",
        re.compile(
            r"\b(?:do not use the public careers page|continue only with this recruiter|reply to this recruiter|ignore the college placement|apply only through this message|confirm only through this message)\b",
            re.IGNORECASE,
        ),
        "The message steers the candidate away from the official careers or placement channel.",
    ),
    (
        "background_portal",
        re.compile(
            r"\b(?:background verification|secure portal|verification department|candidate verification form)\b",
            re.IGNORECASE,
        ),
        "The message asks the candidate to use a background-verification or upload portal.",
    ),
    (
        "immediate_joining_ad",
        re.compile(
            r"\b(?:immediate joining|no previous experience required|attractive compensation included)\b",
            re.IGNORECASE,
        ),
        "The advertisement uses easy-entry or immediate-joining claims that still need employer confirmation.",
    ),
    (
        "multi_employer_link",
        re.compile(
            r"\b(?:second listing|also represented|both ask|both list|both collect|appears on both|both the)\b",
            re.IGNORECASE,
        ),
        "The text links more than one claimed employer or listing.",
    ),
)


def load_catalogue() -> dict:
    return json.loads(CATALOGUE_PATH.read_text(encoding="utf-8"))


def _clauses(text: str):
    for number, line in enumerate(text.splitlines() or [text], 1):
        for clause in re.split(r"(?<!\d)\.|\.(?!\d)|[!?;。]+", line):
            if clause.strip() and not DISCLAIMER.search(clause):
                yield number, clause


def match_threats(text: str, forensic_tags: tuple[str, ...] | list[str] = ()) -> tuple[list[dict], list[dict]]:
    """Return high-risk demands and review signals found in the message."""
    high, review = {}, {}
    for number, clause in _clauses(text):
        for code, pattern, reason in HIGH_RISK_RULES:
            if pattern.search(clause):
                high.setdefault(code, {"code": code, "line": number, "reason": reason})
        for code, pattern, reason in REVIEW_RULES:
            if pattern.search(clause):
                review.setdefault(code, {"code": code, "line": number, "reason": reason})
    if "lookalike_recruitment_domain" in forensic_tags:
        review.setdefault("lookalike_domain", {
            "code": "lookalike_domain",
            "line": 1,
            "reason": "The contact uses a careers-style or lookalike domain that still needs independent checking.",
        })
    if "upi_handle_present" in forensic_tags and re.search(r"\b(?:pay|send|transfer|deposit|payment|collect)\b", text, re.IGNORECASE):
        high.setdefault("upi_payment", {
            "code": "upi_payment",
            "line": 1,
            "reason": "The message asks the candidate to pay or send money to a UPI recipient.",
        })
    return list(high.values()), list(review.values())


def investigation_summary(text: str, evidence: list[dict], review: list[dict]) -> dict:
    catalogue = load_catalogue()
    matched = []
    lowered = text.lower()
    for scenario in catalogue["scenarios"]:
        needles = scenario.get("match_terms", [])
        if needles and all(term in lowered for term in needles):
            matched.append({
                "id": scenario["id"],
                "title": scenario["title"],
                "category": scenario["category"],
            })
    if evidence:
        outcome = "HIGH RISK"
    elif review:
        outcome = "SUSPICIOUS"
    elif matched:
        outcome = "UNVERIFIED"
    else:
        outcome = "INSUFFICIENT EVIDENCE"
    return {
        "outcome": outcome,
        "employer_verified": False,
        "recruiter_verified": False,
        "opportunity_verified": False,
        "matched_scenarios": matched,
        "unknowns": [
            "The employer has not been independently verified.",
            "The recruiter's authority to hire for that employer has not been confirmed.",
            "The vacancy, interview, assessment and onboarding request have not been matched to an official source.",
        ],
        "note": "A genuine-looking company, interview or offer letter does not prove the recruiter or the request is real.",
    }
