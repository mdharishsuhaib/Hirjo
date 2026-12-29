"""Local triage: direct requests are evidence, statistical similarity is advisory."""

import json
import re
from pathlib import Path

from .dataset import ARTIFACTS, normalize
from .graph import extract_signals, retrieve_graph_context
from .privacy import redact_text
from .rag import synthesize_cited_guidance
from .entity_graph import clues_in_text
from .threats import investigation_summary, match_threats

MAX_CHARS = 30_000
CONTACTS = {
    "email": re.compile(r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[a-z]{2,}"),
    "url": re.compile(r"\b(?:https?://|www\.)\S+"),
    "phone_like": re.compile(r"(?<!\d)(?:\+?\d[ -]?){9,14}\d(?!\d)"),
}
FEE = re.compile(
    r"\b(?:registration|onboarding|application|recruitment|interview|processing|"
    r"training|refundable|joining|placement|verification|visa|certificate|"
    r"certification|laptop)\s+"
    r"(?:fees?|charges?|deposit)\b"
    r"|\bsecurity deposit\b"
)
PAY = re.compile(r"\b(?:pay|send|transfer|deposit|remit|submit)\b")
MANDATORY = re.compile(r"\b(?:required|mandatory|compulsory|payable|must be paid)\b")
SECRET = re.compile(r"\b(?:otp|one[- ]time (?:password|code)|upi pin|cvv|password|passcode)\b")
SHARE = re.compile(r"\b(?:share|provide|tell|send|submit|forward|confirm|disclose|enter)\b(?!\s+you\b)")
DISCLAIMER = re.compile(
    r"\b(?:no|never|not|without|neither|avoid|beware|warning|scam|fraud|"
    r"don['’]t|doesn['’]t|won['’]t|shouldn['’]t|mustn['’]t)\b"
)
REASONS = {
    "fee_request": "The message requests a recruitment-related fee or deposit.",
    "secret_request": "The message asks for a password, OTP or financial secret.",
}


def findings(text: str) -> list[dict]:
    found = {}
    for number, line in enumerate(text.splitlines(), 1):
        line = re.sub(r"\brs\.(?=\s*\d)", "rs ", normalize(line))
        for clause in re.split(r"(?<!\d)\.|\.(?!\d)|[!?;。]+", line):
            if DISCLAIMER.search(clause):
                continue
            fee = FEE.search(clause)
            if fee and (PAY.search(clause[:fee.start()]) or MANDATORY.search(clause[fee.end():])):
                found.setdefault("fee_request", number)
            secret = SECRET.search(clause)
            if secret and SHARE.search(clause[:secret.start()]):
                found.setdefault("secret_request", number)
    return [{"code": key, "line": line, "reason": REASONS[key]} for key, line in found.items()]


def select_model(directory: Path = ARTIFACTS) -> dict:
    reports = []
    for name in ("unigram", "bigram", "bert", "bert_tuned"):
        path = directory / name / "metrics.json"
        if path.exists():
            report = json.loads(path.read_text(encoding="utf-8"))
            if report["arm"] != name:
                raise ValueError("Model and evaluation metadata disagree")
            reports.append(report)
    if not reports:
        raise FileNotFoundError("No trained models. Run recruitshield.train or use --rules-only.")
    if len({r["split_sha256"] for r in reports}) != 1:
        raise ValueError("Models have different data splits; retrain before comparing.")
    return min(reports, key=lambda r: (-r["validation"]["average_precision"], r["arm"]))


def score(text: str, *, arm: str | None = None) -> dict:
    if arm is None:
        report = select_model()
        name = report["arm"]
    else:
        path = ARTIFACTS / arm / "metrics.json"
        report = json.loads(path.read_text(encoding="utf-8"))
        name = arm
    path = ARTIFACTS / name
    if name == "bert":
        from . import bert
        value = bert.predict(bert.load(path), [text])[0]
    elif name == "bert_tuned":
        from . import bert
        value = bert.predict_tuned(bert.load(path), [text])[0]
    else:
        import joblib
        # Only load locally trained artifacts; joblib is not a safe interchange format.
        pipeline = joblib.load(path / "pipeline.joblib")
        value = float(pipeline.predict_proba([text])[0, 1])
    return {
        "model": name,
        "uncalibrated_score": value,
        "review_threshold": report["threshold"],
        "flagged_for_review": value >= report["threshold"],
    }


def _build_checklist(signals: list[str], evidence: list[dict]) -> list[dict]:
    items = [
        {"id": "careers_page", "label": "Look up the company independently and verify this role on its official careers page.", "done": False},
        {"id": "sender_domain", "label": "Verify the recruiter's email domain matches the organization's official domain.", "done": False},
    ]
    if evidence or "fee_request" in signals or "upi_handle_present" in signals or "task_unlock_deposit" in signals:
        items.append({"id": "refuse_payment", "label": "Confirm zero payment, deposit, or UPI PIN entry is being sent.", "done": False})
    if "overseas_offer" in signals:
        items.append({"id": "emigrate_check", "label": "Check employer and recruiting agent license on MEA eMigrate (emigrate.gov.in).", "done": False})
    if "campus_internship_scam" in signals:
        items.append({"id": "placement_cell", "label": "Verify internship legitimacy with your university/college placement cell.", "done": False})
    if evidence or "task_scam_signal" in signals:
        items.append({"id": "preserve_evidence", "label": "Capture uncropped screenshots, sender handles, and UTR/receipts if money was sent.", "done": False})
    return items


def inspect(text: str, *, rules_only: bool = False, version: str = "v1") -> dict:
    if version == "v2":
        from .detector_v2 import inspect as inspect_v2
        return inspect_v2(text, rules_only=rules_only)
    if version != "v1":
        raise ValueError("Detector version must be v1 or v2.")
    if len(text) > MAX_CHARS:
        raise ValueError(f"Input exceeds {MAX_CHARS} characters.")
    normalized = normalize(text)
    if not normalized:
        raise ValueError("Paste a non-empty offer or job description.")

    redaction = redact_text(text)
    evidence = findings(redaction.redacted_text)
    extra_high, review_signals = match_threats(redaction.redacted_text, redaction.forensic_tags)
    seen = {item["code"] for item in evidence}
    for item in extra_high:
        if item["code"] not in seen:
            evidence.append(item)
            seen.add(item["code"])
    contacts = {name: len(pattern.findall(normalized)) for name, pattern in CONTACTS.items()}
    prose = normalized
    for pattern in CONTACTS.values():
        prose = pattern.sub(" ", prose)

    rank = None
    if rules_only:
        skipped = "Rules-only mode."
    elif len(re.findall(r"\b[a-z]{2,}\b", prose)) < 12:
        skipped = "Too little Latin-script prose for this historical ad model."
    else:
        rank = score(normalize(redaction.redacted_text))
        skipped = None

    ranking_flagged = bool(rank and rank.get("flagged_for_review"))
    signals = extract_signals(
        redaction.redacted_text,
        rule_codes=[item["code"] for item in evidence] + [item["code"] for item in review_signals],
        forensic_tags=redaction.forensic_tags,
        ranking_flagged=ranking_flagged,
        total_masked=redaction.total_masked,
    )
    graph_context = retrieve_graph_context(signals)
    rag_query = f"{redaction.redacted_text[:1200]} {' '.join(signals)}".strip()
    rag_context = synthesize_cited_guidance(
        rag_query,
        signals=signals,
        graph_boosts=graph_context["doc_boosts"],
        top_k=4,
        mode="hybrid_graph",
    )

    actions = [
        "Do not pay to secure a role or share OTPs, passwords, bank details or identity documents.",
        "Find the company's careers page independently and confirm the vacancy and sender with HR.",
    ]
    if evidence:
        actions.append("Pause contact and preserve the original message and any payment receipts.")
    codes = {item["code"] for item in evidence} | {item["code"] for item in review_signals}
    if "software_install" in codes:
        actions.append("Do not install the attached application. Confirm the interview platform with the employer independently.")
    if "money_mule" in codes or "personal_account_transfer" in codes:
        actions.append("Do not receive or forward funds. Contact your bank if money has already moved.")
    if "passport_surrender" in codes:
        actions.append("Do not surrender original identity documents or travel on this request.")
    if "qr_present" in codes or "qr_payment" in codes:
        actions.append("Do not scan a QR code to confirm an interview or make a payment.")
    if "identity_document_request" in codes or "biometric_request" in codes:
        actions.append("Do not send Aadhaar, PAN, passport scans or facial recordings to an unverified recruiter.")
    if "credential_theft" in codes or "secret_request" in codes:
        actions.append("If a password or OTP was already shared, change it from a trusted device and revoke active sessions.")
    if "fee_request" in codes or "tanglish_fee" in codes or "task_unlock_deposit" in codes:
        actions.append("If money was already sent, contact your bank immediately and call 1930.")
    if review_signals and not evidence:
        actions.append("Pause and confirm the recruiter, vacancy and request through contact details obtained independently.")

    investigation = investigation_summary(redaction.redacted_text, evidence, review_signals)
    investigation["relationship_clues"] = clues_in_text(text)
    investigation["unsupported_outcomes"] = ["SOURCE MATCHED", "IMPERSONATION"]

    if evidence:
        status_label = "Warning sign found"
    elif review_signals or ranking_flagged or graph_context["matched_typologies"]:
        status_label = "Elevated review signals"
    else:
        status_label = "Cannot confirm this offer"

    return {
        "risk": "High Risk" if evidence else "Insufficient Evidence",
        "status_label": status_label,
        "evidence": evidence,
        "review_signals": review_signals,
        "investigation": investigation,
        "contact_counts": contacts,
        "redacted_text": redaction.redacted_text,
        "privacy": redaction.to_dict(),
        "ranking": rank,
        "ranking_skipped": skipped,
        "graph": {
            "active_signals": graph_context["active_signals"],
            "matched_typologies": graph_context["matched_typologies"],
            "reasoning_paths": graph_context["reasoning_paths"],
            "subgraph": graph_context["subgraph"],
        },
        "rag": rag_context,
        "checklist": _build_checklist(signals, evidence),
        "limitation": "No employer, vacancy or sender was verified. A score is not a fraud probability.",
        "actions": actions,
        "india_guidance": "If money was lost to suspected cyber fraud, call 1930 immediately. "
                          "Review and file any complaint yourself at https://cybercrime.gov.in/. "
                          "National Career Service helpline: 1514. "
                          "If Aadhaar biometrics may be misused, use the UIDAI biometric lock.",
        "detector_version": "v1",
    }
