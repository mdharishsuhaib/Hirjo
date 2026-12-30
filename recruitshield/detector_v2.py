"""Hirjo Detector V2. Investigation path that preserves V1 decisions."""

from __future__ import annotations

import re

from .detector_v1 import inspect as inspect_v1
from .investigation_categories import identify_categories
from .privacy import extract_safe_features, redact_text

WARNING_RE = re.compile(
    r"\b(?:never|avoid|beware|warning|do not|don't|dont|doesn't|won't|shouldn't|mustn't)\b",
    re.IGNORECASE,
)

THREE_QUESTIONS = (
    {
        "id": "employer",
        "question": "Is the employer authentic?",
        "verified": False,
        "status": "Not independently verified",
    },
    {
        "id": "recruiter",
        "question": "Is the recruiter authorized?",
        "verified": False,
        "status": "Not independently verified",
    },
    {
        "id": "opportunity",
        "question": "Is the specific vacancy, offer or request genuine?",
        "verified": False,
        "status": "Not independently verified",
    },
)

REVIEW_PATTERNS = (
    (
        "selected_without_process",
        re.compile(
            r"\b(?:selected|shortlisted|hired|approved)\b.{0,120}\bwithout\b.{0,30}\b(?:interview|application|assessment)\b"
            r"|\bwithout (?:an |a )?(?:interview|application|assessment)\b"
            r"|\bno interview\b",
            re.IGNORECASE,
        ),
        "The message claims selection without a credible application or interview history.",
    ),
    (
        "off_platform_joining",
        re.compile(
            r"\b(?:telegram|whatsapp)\b.{0,50}\b(?:hr|joining|interview|offer|recruiter)\b"
            r"|\b(?:hr|joining|interview|offer|recruiter)\b.{0,50}\b(?:telegram|whatsapp)\b",
            re.IGNORECASE,
        ),
        "The message moves hiring or joining onto Telegram or WhatsApp.",
    ),
    (
        "task_recruitment",
        re.compile(
            r"\b(?:rate|rating|like|liking|review|reviewing)\b.{0,40}\b(?:place|product|hotel|app|listing|video)s?\b"
            r"|\b(?:task|commission)\b.{0,40}\b(?:earn|withdraw|unlock)\b"
            r"|\b(?:prepaid task|task[- ]based (?:job|work)|commission[- ]based task|merchant task)s?\b"
            r"|\b(?:complete|finish)\b.{0,20}\btasks?\b.{0,40}\b(?:earn|commission|withdraw|unlock)\b"
            r"|\b(?:product optimization|daily performance-based earnings)\b",
            re.IGNORECASE,
        ),
        "The message describes rating, liking or task work as the job.",
    ),
    (
        "task_earnings_unlock",
        re.compile(
            r"\b(?:unlock|release|withdraw)\b.{0,40}\b(?:earnings|commission|tasks?|wallet)\b"
            r"|\b(?:earnings|commission|wallet)\b.{0,40}\b(?:unlock|release|withdraw)\b",
            re.IGNORECASE,
        ),
        "The message ties displayed task earnings to an unlock or withdrawal step.",
    ),
    (
        "unrealistic_compensation",
        re.compile(
            r"\b(?:earn|salary|income)\b.{0,40}\b(?:per day|daily|a day)\b.{0,20}\b(?:rs\.?|inr|₹)?\s*[0-9,]{4,}"
            r"|\bdaily earnings\b.{0,30}\b(?:rs\.?|inr|₹)?\s*[0-9,]{4,}"
            r"|\b(?:rs\.?|inr|₹)\s*[0-9,]{4,}.{0,24}\b(?:per day|daily|a day)\b"
            r"|\bwork from home\b.{0,40}\b(?:rs\.?|inr|₹)\s*[0-9,]{4,}",
            re.IGNORECASE,
        ),
        "The message claims unusually high pay for lightly described work.",
    ),
    (
        "unverified_document_channel",
        re.compile(
            r"\b(?:send|share|submit|upload|provide|whatsapp)\b.{0,80}\b(?:aadhaar|aadhar|pan(?:\s+card)?|passport|marksheet|mark sheet|bank statements?|salary slips?|passbook|id proof|identity documents?|identification documents?)\b"
            r"|\b(?:aadhaar|aadhar|pan(?:\s+card)?|passport|salary slips?|passbook)\b.{0,80}\b(?:whatsapp|telegram)\b"
            r"|\b(?:whatsapp|telegram)\b.{0,80}\b(?:aadhaar|aadhar|pan(?:\s+card)?|passport|salary slips?|passbook|documents?)\b",
            re.IGNORECASE,
        ),
        "The message asks for identity or financial documents through the current channel.",
    ),
    (
        "document_harvesting",
        re.compile(
            r"\b(?:aadhaar|aadhar|pan(?:\s+card)?|passport|id proof)\b.{0,80}\b(?:selfie|photo|photograph|scan|copy|front and back)\b"
            r"|\b(?:selfie|photo|photograph)\b.{0,40}\b(?:with )?(?:aadhaar|aadhar|pan|passport|id)\b"
            r"|\b(?:submit|send|share|upload)\b.{0,80}\b(?:kyc|identity pack|full kyc|following documents)\b",
            re.IGNORECASE,
        ),
        "The message asks for identity documents, selfies or a KYC pack before the employer is verified.",
    ),
    (
        "fake_interview_channel",
        re.compile(
            r"\b(?:private|unofficial|instant|direct)\b.{0,24}\b(?:video )?interview\b"
            r"|\binterview\b.{0,40}\b(?:without (?:an )?application|no application|no resume)\b"
            r"|\b(?:ai|automated|recorded)\b.{0,20}\binterview\b"
            r"|\binterview\b.{0,50}\b(?:identity[- ]verification|facial recording|submit (?:your )?(?:id|aadhaar|pan))\b"
            r"|\bidentity[- ]verification\b"
            r"|\b(?:facial|biometric|face)\b.{0,30}\b(?:recording|verification|scan|video)\b",
            re.IGNORECASE,
        ),
        "The interview request is unofficial, automated, or tied to identity capture.",
    ),
    (
        "remote_access_request",
        re.compile(
            r"\b(?:anydesk|teamviewer|ultraviewer|rustdesk|ammyy|remote desktop|screen[- ]shar(?:e|ing)|remote[- ]access)\b"
            r"|\b(?:install|download)\b.{0,40}\b(?:interview|assessment)\b.{0,30}\b(?:apk|exe|client|application|software)\b",
            re.IGNORECASE,
        ),
        "The message asks for remote-access, screen-sharing or interview software.",
    ),
    (
        "claimed_hr_authority",
        re.compile(
            r"\b(?:i am|this is)\b.{0,30}\b(?:hr|human resources|recruiter|talent acquisition)\b"
            r"|\bhr representative\b",
            re.IGNORECASE,
        ),
        "The sender claims HR or recruiter authority that has not been independently verified.",
    ),
)


INSTRUCTION_RE = re.compile(
    r"\b(?:share|provide|send|submit|forward|disclose)\b.{0,48}\b(?:following|these|below|information|details)\b"
    r"|\bplease share\b",
    re.IGNORECASE,
)
CREDENTIAL_ITEM_RE = re.compile(
    r"\b(?:otp|one[- ]time (?:password|code)|upi pin|password|passcode|cvv)\b",
    re.IGNORECASE,
)
TASK_PAYMENT_RE = re.compile(
    r"\b(?:deposit|pay|recharge|payment)\b.{0,80}\b(?:access|activate|unlock|start|withdraw)\b.{0,40}\b(?:tasks?|work|wallet|earnings)\b"
    r"|\b(?:access|activate|unlock|start)\b.{0,40}\b(?:premium |company )?tasks?\b.{0,80}\b(?:deposit|pay|recharge|payment)\b"
    r"|\b(?:deposit|pay|recharge)\b.{0,40}\b(?:wallet|activation fee)\b",
    re.IGNORECASE,
)
FEE_WORDING_RE = re.compile(
    r"\b(?:software activation|technical assessment|assessment|activation|interview|registration|onboarding)\s+fee\b"
    r"|\bpay\b.{0,40}\b(?:assessment|activation|software)\b.{0,24}\bfee\b",
    re.IGNORECASE,
)
PORTAL_RE = re.compile(
    r"\b(?:portal|upload|candidate verification form|secure portal)\b",
    re.IGNORECASE,
)


def _clauses(text: str) -> list[str]:
    clauses = []
    for line in text.splitlines() or [text]:
        clauses.extend(part.strip() for part in re.split(r"(?<!\d)\.|\.(?!\d)|[!?;。]+", line) if part.strip())
    return clauses


def _windows(text: str) -> list[str]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    windows = []
    for index in range(len(lines)):
        chunk = []
        for line in lines[index:index + 10]:
            if WARNING_RE.search(line):
                break
            chunk.append(line)
        if chunk:
            windows.append(" ".join(chunk))
    return windows


def _signal(code: str, reason: str, excerpt: str = "") -> dict:
    item = {"code": code, "reason": reason, "layer": "recruitment_risk_investigation"}
    if excerpt:
        item["excerpt"] = excerpt[:240]
    return item


def _credential_list_signal(text: str) -> dict | None:
    lines = text.splitlines() or [text]
    for index, line in enumerate(lines):
        if WARNING_RE.search(line) or not INSTRUCTION_RE.search(line):
            continue
        excerpts = []
        for follow in lines[index:index + 12]:
            if WARNING_RE.search(follow):
                continue
            if CREDENTIAL_ITEM_RE.search(follow):
                excerpts.append(follow.strip())
        if excerpts:
            return _signal(
                "credential_list_request",
                "The message asks the candidate to share an OTP, UPI PIN or other secret listed after the instruction.",
                "; ".join(excerpts),
            )
    return None


def investigate_review_signals(text: str, safe_features: dict) -> list[dict]:
    found = {}
    redacted = redact_text(text).redacted_text
    search_spans = _clauses(redacted) + _windows(redacted)
    for clause in search_spans:
        if WARNING_RE.search(clause):
            continue
        for code, pattern, reason in REVIEW_PATTERNS:
            if pattern.search(clause):
                found.setdefault(code, _signal(code, reason, clause))
    credential_list = _credential_list_signal(redacted)
    if credential_list:
        found.setdefault(credential_list["code"], credential_list)
    collapsed = re.sub(r"\s+", " ", redacted)
    if not WARNING_RE.search(collapsed) or TASK_PAYMENT_RE.search(collapsed):
        task_payment = TASK_PAYMENT_RE.search(collapsed)
        if task_payment and not WARNING_RE.search(task_payment.group(0)):
            found.setdefault("task_payment_to_access", _signal(
                "task_payment_to_access",
                "The message requires a deposit or payment to access, activate or start task work.",
                task_payment.group(0),
            ))
    fee_wording = None
    for clause in search_spans:
        if WARNING_RE.search(clause):
            continue
        fee_wording = FEE_WORDING_RE.search(clause)
        if fee_wording:
            break
    if fee_wording:
        found.setdefault("fee_wording_present", _signal(
            "fee_wording_present",
            "The message names a recruitment, assessment or software-activation fee.",
            fee_wording.group(0),
        ))
    tags = set(safe_features.get("forensic_tags") or [])
    if "lookalike_recruitment_domain" in tags:
        found.setdefault("lookalike_domain", {
            "code": "lookalike_domain",
            "reason": "A careers-style or lookalike domain needs independent checking.",
            "layer": "recruitment_risk_investigation",
        })
    if "off_platform_messaging_link" in tags or "free_webmail_contact" in tags:
        found.setdefault("unverified_contact_channel", {
            "code": "unverified_contact_channel",
            "reason": "The contact channel is not independently verified as an official employer channel.",
            "layer": "recruitment_risk_investigation",
        })
    if safe_features.get("payment_request_present") and not safe_features.get("credential_request_present"):
        found.setdefault("payment_request_present", {
            "code": "payment_request_present",
            "reason": "The message asks for a payment. This needs review unless a harmful payment demand is already established.",
            "layer": "recruitment_risk_investigation",
        })
    return list(found.values())


PAUSE_ACTION = (
    "Pause and confirm the recruiter, vacancy and request through contact details obtained independently."
)
SIGNAL_ACTIONS = {
    "task_recruitment": "Do not treat rating, liking or task work as a confirmed job, and do not pay to start it.",
    "task_earnings_unlock": "Do not pay to unlock displayed task earnings, commission or a wallet withdrawal.",
    "unrealistic_compensation": "Confirm unusually high pay claims on the employer's official careers page before you reply.",
    "fake_interview_channel": "Confirm the interview through the employer's official careers page or published HR contact.",
    "remote_access_request": "Do not install remote-access software or enable screen sharing for an unverified recruiter.",
    "document_harvesting": "Do not send Aadhaar, PAN, passport scans or facial recordings to an unverified recruiter.",
    "unverified_document_channel": "Do not send identity or financial documents through this unverified channel.",
    "off_platform_joining": "Confirm the recruiter through contact details published by the employer, not only through Telegram or WhatsApp.",
    "selected_without_process": "Confirm the vacancy independently. Selection without an application or interview still needs employer confirmation.",
    "credential_list_request": "Do not share an OTP, UPI PIN, password or other secret with this recruiter.",
    "task_payment_to_access": "Do not deposit money or recharge a wallet to access, activate or start task work.",
    "fee_wording_present": "Do not pay a recruitment, assessment or software-activation fee to continue.",
}


def _append_unique(items: list, value) -> None:
    if value not in items:
        items.append(value)


def _complete_investigation_report(investigation: dict) -> dict:
    completed = dict(investigation)
    completed.setdefault("three_questions", [dict(item) for item in THREE_QUESTIONS])
    completed.setdefault(
        "clue_note",
        "Shared phone numbers, domains and UPI identifiers are clues, not proof.",
    )
    completed.setdefault(
        "independence_note",
        "A genuine employer does not automatically establish that the recruiter or offer is genuine.",
    )
    completed.setdefault(
        "layers",
        {
            "communication_analysis": {
                "harmful_demand_detection": "v1_preserved",
                "recruitment_risk_investigation": "review_signals_only",
            },
            "evidence_and_intelligence": "local_ranking_graph_and_advisories",
            "decision_and_guidance": "conservative_v1_result",
        },
    )
    completed.setdefault(
        "source_verification",
        {
            "links_in_message_opened": False,
            "official_source_used": False,
            "note": "Links supplied in the message are never opened and are not used as sole verification.",
        },
    )
    completed["employer_verified"] = False
    completed["recruiter_verified"] = False
    completed["opportunity_verified"] = False
    return completed


def attach_investigation_signals(text: str, report: dict) -> dict:
    """Combine the Priority 1 investigation report with Priority 2 review signals.

    Detector V1 risk, evidence and classification stay unchanged.
    """
    attached = dict(report)
    review_signals = []
    for item in attached.get("review_signals") or []:
        if item.get("code") == "background_portal" and not PORTAL_RE.search(text):
            continue
        review_signals.append(item)
    attached["review_signals"] = review_signals
    safe_features = extract_safe_features(text)
    v2_signals = investigate_review_signals(text, safe_features)
    investigation = _complete_investigation_report(attached.get("investigation") or {})
    investigation["safe_features"] = safe_features
    investigation["v2_review_signals"] = v2_signals
    if (
        v2_signals
        and attached.get("risk") != "High Risk"
        and investigation.get("outcome") in {None, "INSUFFICIENT EVIDENCE", "UNVERIFIED"}
    ):
        investigation["outcome"] = "SUSPICIOUS"
    attached["investigation"] = investigation
    investigation["categories"] = identify_categories(attached)
    investigation["category_note"] = (
        "Each name describes the type of concern found in the message. "
        "These names do not change the main result."
    )
    if attached.get("risk") != "High Risk":
        ranking_flagged = bool((attached.get("ranking") or {}).get("flagged_for_review"))
        graph_hit = bool((attached.get("graph") or {}).get("matched_typologies"))
        if attached.get("review_signals") or v2_signals or ranking_flagged or graph_hit:
            attached["status_label"] = "Elevated review signals"
        else:
            attached["status_label"] = "Cannot confirm this offer"

    actions = list(attached.get("actions") or [])
    codes = {item["code"] for item in v2_signals}
    for code, action in SIGNAL_ACTIONS.items():
        if code in codes:
            _append_unique(actions, action)
    if v2_signals and attached.get("risk") != "High Risk":
        _append_unique(actions, PAUSE_ACTION)
    attached["actions"] = actions

    checklist = [dict(item) for item in attached.get("checklist") or []]
    checklist_ids = {item.get("id") for item in checklist}
    if codes & {"task_recruitment", "task_earnings_unlock", "task_payment_to_access"} and "preserve_evidence" not in checklist_ids:
        checklist.append({
            "id": "preserve_evidence",
            "label": "Capture uncropped screenshots, sender handles, and UTR/receipts if money was sent.",
            "done": False,
        })
    if codes & {"document_harvesting", "unverified_document_channel", "fake_interview_channel"} and "refuse_documents" not in checklist_ids:
        checklist.append({
            "id": "refuse_documents",
            "label": "Confirm that no identity documents, selfies or facial recordings are sent through this channel.",
            "done": False,
        })
    if "credential_list_request" in codes and "refuse_credentials" not in checklist_ids:
        checklist.append({
            "id": "refuse_credentials",
            "label": "Confirm that no OTP, UPI PIN or password is shared through this channel.",
            "done": False,
        })
    if "remote_access_request" in codes and "refuse_remote_access" not in checklist_ids:
        checklist.append({
            "id": "refuse_remote_access",
            "label": "Confirm that no remote-access tool or screen sharing is enabled for this recruiter.",
            "done": False,
        })
    attached["checklist"] = checklist
    attached["never_declared_safe"] = True
    attached["classification_source"] = "v1_preserved"
    attached.update(user_facing_outcome(attached))
    return attached


def user_facing_outcome(report: dict) -> dict:
    """Map the frozen V1 result and review status to a candidate-facing outcome."""
    if report.get("risk") == "High Risk":
        return {
            "user_outcome": "High Risk",
            "recommended_action": (
                "Stop. Do not pay, share credentials or follow the requested harmful instruction."
            ),
        }
    if report.get("status_label") == "Elevated review signals":
        return {
            "user_outcome": "Verification Needed",
            "recommended_action": (
                "Independently verify the employer, recruiter and vacancy before proceeding."
            ),
        }
    return {
        "user_outcome": "Unable to Verify",
        "recommended_action": (
            "Obtain additional information and verify the offer through official company channels."
        ),
    }


def inspect(text: str, *, rules_only: bool = False) -> dict:
    report = attach_investigation_signals(text, inspect_v1(text, rules_only=rules_only))
    report["detector_version"] = "v2"
    report["baseline_version"] = "v1"
    report["never_declared_safe"] = True
    report["classification_source"] = "v1_preserved"
    return report
