"""Validate an independent real-world evidence corpus. No URL fetching."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from .detector import inspect
from .privacy import AADHAAR_RE, EMAIL_RE, PAN_RE, PHONE_RE, UPI_RE

ROOT = Path(__file__).resolve().parent
CORPUS_PATH = ROOT / "knowledge" / "realworld_corpus.json"
RESULTS_PATH = ROOT.parent / "results" / "realworld_eval.json"

ALLOWED_LABELS = {"high_risk", "suspicious", "legitimate", "unresolved"}
ALLOWED_SPLITS = {"development", "holdout"}
REQUIRED_FIELDS = (
    "case_id",
    "is_synthetic",
    "campaign_id",
    "source_url",
    "publication_date",
    "retrieved_date",
    "redacted_text",
    "pii_removed",
    "reviewers",
    "reviewer_labels",
    "adjudicated_label",
    "split",
)

NOT_COLLECTED_NOTE = (
    "No independently documented real-world cases have been collected or reviewed. "
    "Do not report synthetic metrics as real-world performance."
)
PENDING_REVIEW_NOTE = (
    "Public cases have been collected and are waiting for two independent reviewer labels. "
    "Real-world performance has not been measured. "
    "Do not report synthetic metrics as real-world performance."
)
SEPARATE_NOTE = (
    "Real-world metrics are reported separately from the synthetic benchmark. "
    "A SUSPICIOUS signal is not a confirmed scam finding."
)
PRELIMINARY_NOTE = (
    "This is a preliminary reviewer-referenced holdout measurement. "
    "Human labels are independent review decisions, not court-proven fraud findings. "
    "Complaint-site records remain allegations unless independently corroborated. "
    "A small sample cannot support broad real-world performance claims."
)


def load_corpus(path: Path | None = None) -> dict:
    target = path or CORPUS_PATH
    return json.loads(target.read_text(encoding="utf-8"))


def _has_personal_identifiers(text: str) -> bool:
    return bool(
        EMAIL_RE.search(text)
        or UPI_RE.search(text)
        or PAN_RE.search(text)
        or AADHAAR_RE.search(text)
        or PHONE_RE.search(text)
    )


def validate_case(case: dict) -> list[str]:
    errors = []
    for field in REQUIRED_FIELDS:
        if field not in case or case[field] in (None, ""):
            errors.append(f"{case.get('case_id', '?')}: missing {field}")
    if errors:
        return errors
    case_id = case["case_id"]
    if case["is_synthetic"] is not False:
        errors.append(f"{case_id}: synthetic cases are not allowed in the real-world corpus")
    if case["pii_removed"] is not True:
        errors.append(f"{case_id}: personal information must be removed")
    if not str(case["source_url"]).startswith(("http://", "https://")):
        errors.append(f"{case_id}: source_url must be an original public URL")
    reviewers = case["reviewers"]
    labels = case["reviewer_labels"]
    if not isinstance(reviewers, list) or len(set(reviewers)) < 2:
        errors.append(f"{case_id}: two independent reviewers are required")
    if not isinstance(labels, list) or len(labels) != len(reviewers):
        errors.append(f"{case_id}: each reviewer must record a label")
    elif any(label not in ALLOWED_LABELS for label in labels):
        errors.append(f"{case_id}: reviewer labels must be one of {sorted(ALLOWED_LABELS)}")
    elif len(set(labels)) > 1 and case["adjudicated_label"] != "unresolved" and not case.get("adjudication_note"):
        errors.append(f"{case_id}: reviewer disagreement must stay unresolved unless adjudicated")
    if case["adjudicated_label"] not in ALLOWED_LABELS:
        errors.append(f"{case_id}: adjudicated_label is invalid")
    if case["split"] not in ALLOWED_SPLITS:
        errors.append(f"{case_id}: split must be development or holdout")
    if _has_personal_identifiers(case["redacted_text"]):
        errors.append(f"{case_id}: redacted_text still contains personal identifiers")
    return errors


def validate_corpus(corpus: dict) -> list[str]:
    errors = []
    cases = corpus.get("cases")
    if not isinstance(cases, list):
        return ["corpus.cases must be a list"]
    seen_ids = set()
    campaign_splits = defaultdict(set)
    for case in cases:
        errors.extend(validate_case(case))
        case_id = case.get("case_id")
        if case_id in seen_ids:
            errors.append(f"{case_id}: duplicate case_id")
        seen_ids.add(case_id)
        if case.get("campaign_id") and case.get("split"):
            campaign_splits[case["campaign_id"]].add(case["split"])
    for campaign_id, splits in campaign_splits.items():
        if len(splits) > 1:
            errors.append(f"{campaign_id}: related campaign cases must stay in one split")
    return errors


def _empty_report() -> dict:
    from .evidence_collection import inbox_status

    inbox = inbox_status()
    pending = inbox["collected_count"] > 0
    return {
        "status": inbox["status"] if pending else "not_collected",
        "case_count": 0,
        "collected_count": inbox["collected_count"],
        "pending_review_count": inbox["pending_review_count"],
        "awaiting_adjudication_count": inbox.get("awaiting_adjudication_count", 0),
        "campaign_count": 0,
        "metrics": None,
        "separate_from_synthetic_benchmark": True,
        "synthetic_only": False,
        "note": PENDING_REVIEW_NOTE if pending else NOT_COLLECTED_NOTE,
        "signal_note": SEPARATE_NOTE,
        "sample_size_note": (
            f"{inbox['collected_count']} collected cases are a starting sample only. "
            "They cannot support broad real-world performance claims."
            if pending
            else "No scored real-world sample is available."
        ),
    }


def _wilson_interval(successes: int, total: int, z: float = 1.96) -> list[float] | None:
    if total <= 0:
        return None
    proportion = successes / total
    z2 = z * z
    denominator = 1 + z2 / total
    centre = proportion + z2 / (2 * total)
    margin = z * ((proportion * (1 - proportion) / total + z2 / (4 * total * total)) ** 0.5)
    return [round((centre - margin) / denominator, 4), round((centre + margin) / denominator, 4)]


def _safe_div(numerator: int, denominator: int) -> float | None:
    if denominator <= 0:
        return None
    return numerator / denominator


def _campaign_metrics(cases: list[dict]) -> dict:
    by_campaign = defaultdict(list)
    for case in cases:
        by_campaign[case["campaign_id"]].append(case)

    harmful_campaigns = 0
    harmful_detected = 0
    legitimate_campaigns = 0
    legitimate_false_high_risk = 0
    suspicious_campaigns = 0
    suspicious_high_risk = 0
    unresolved_campaigns = 0
    unresolved_high_risk = 0
    predicted_high_risk = 0
    class_distribution = {
        "high_risk": 0,
        "suspicious": 0,
        "legitimate": 0,
        "unresolved": 0,
        "mixed": 0,
    }

    for campaign_cases in by_campaign.values():
        labels = {case["adjudicated_label"] for case in campaign_cases}
        reports = [inspect(case["redacted_text"], rules_only=True) for case in campaign_cases]
        high_risk = any(report["risk"] == "High Risk" for report in reports)
        if high_risk:
            predicted_high_risk += 1
        if len(labels) == 1:
            class_distribution[next(iter(labels))] += 1
        else:
            class_distribution["mixed"] += 1
        if labels == {"unresolved"} or "unresolved" in labels:
            unresolved_campaigns += 1
            if high_risk:
                unresolved_high_risk += 1
            continue
        if "high_risk" in labels:
            harmful_campaigns += 1
            if high_risk:
                harmful_detected += 1
        elif labels == {"suspicious"}:
            suspicious_campaigns += 1
            if high_risk:
                suspicious_high_risk += 1
        if labels == {"legitimate"}:
            legitimate_campaigns += 1
            if high_risk:
                legitimate_false_high_risk += 1

    true_positive = harmful_detected
    false_negative = harmful_campaigns - harmful_detected
    false_positive = legitimate_false_high_risk
    true_negative = legitimate_campaigns - legitimate_false_high_risk
    precision = _safe_div(true_positive, true_positive + false_positive)
    recall = _safe_div(true_positive, harmful_campaigns)
    specificity = _safe_div(true_negative, legitimate_campaigns)
    f1 = None
    if precision is not None and recall is not None and (precision + recall) > 0:
        f1 = 2 * precision * recall / (precision + recall)
    balanced_accuracy = None
    if recall is not None and specificity is not None:
        balanced_accuracy = (recall + specificity) / 2

    return {
        "campaign_count": len(by_campaign),
        "class_distribution": class_distribution,
        "harmful_campaigns": harmful_campaigns,
        "high_risk_detected": harmful_detected,
        "high_risk_recall": recall,
        "high_risk_recall_ci95": _wilson_interval(harmful_detected, harmful_campaigns),
        "legitimate_campaigns": legitimate_campaigns,
        "legitimate_false_high_risk_count": legitimate_false_high_risk,
        "legitimate_false_high_risk": (
            legitimate_false_high_risk / legitimate_campaigns if legitimate_campaigns else None
        ),
        "legitimate_false_high_risk_ci95": _wilson_interval(
            legitimate_false_high_risk, legitimate_campaigns
        ),
        "suspicious_campaigns": suspicious_campaigns,
        "suspicious_high_risk": suspicious_high_risk,
        "unresolved_campaigns": unresolved_campaigns,
        "unresolved_high_risk": unresolved_high_risk,
        "predicted_high_risk_campaigns": predicted_high_risk,
        "precision": precision,
        "precision_ci95": _wilson_interval(true_positive, true_positive + false_positive),
        "specificity": specificity,
        "specificity_ci95": _wilson_interval(true_negative, legitimate_campaigns),
        "f1": f1,
        "balanced_accuracy": balanced_accuracy,
        "confusion_counts": {
            "reference_high_risk_predicted_high_risk": true_positive,
            "reference_high_risk_predicted_insufficient_evidence": false_negative,
            "reference_legitimate_predicted_high_risk": false_positive,
            "reference_legitimate_predicted_insufficient_evidence": true_negative,
        },
        "note": (
            "Campaign-grouped scores only. Suspicious labels are reported separately and "
            "are not counted as confirmed fraud. A SUSPICIOUS or UNVERIFIED signal is not "
            "counted as a confirmed fraud finding."
        ),
    }


def _case_predictions(cases: list[dict]) -> list[dict]:
    rows = []
    for case in cases:
        report = inspect(case["redacted_text"], rules_only=True)
        rows.append({
            "case_id": case["case_id"],
            "campaign_id": case["campaign_id"],
            "split": case["split"],
            "reference_label": case["adjudicated_label"],
            "v1_risk": report["risk"],
            "v1_status_label": report["status_label"],
        })
    return rows


def evaluate_realworld(corpus: dict | None = None) -> dict:
    data = corpus if corpus is not None else load_corpus()
    cases = data.get("cases") or []
    if not cases:
        return _empty_report()

    errors = validate_corpus(data)
    if errors:
        return {
            "status": "rejected",
            "case_count": len(cases),
            "campaign_count": len({case.get("campaign_id") for case in cases}),
            "metrics": None,
            "errors": errors,
            "separate_from_synthetic_benchmark": True,
            "note": "The real-world corpus failed validation. No performance claim is made.",
            "signal_note": SEPARATE_NOTE,
        }

    development = [case for case in cases if case["split"] == "development"]
    holdout = [case for case in cases if case["split"] == "holdout"]
    return {
        "status": "evaluated",
        "detector": "v1",
        "detector_rules": "frozen",
        "case_count": len(cases),
        "campaign_count": len({case["campaign_id"] for case in cases}),
        "development_size": len(development),
        "holdout_size": len(holdout),
        "predictions": _case_predictions(cases),
        "metrics": {
            "development": _campaign_metrics(development) if development else None,
            "holdout": _campaign_metrics(holdout) if holdout else None,
        },
        "separate_from_synthetic_benchmark": True,
        "synthetic_only": False,
        "note": PRELIMINARY_NOTE,
        "signal_note": SEPARATE_NOTE,
        "sample_size_note": (
            f"{len(cases)} reviewed cases across "
            f"{len({case['campaign_id'] for case in cases})} campaigns. "
            "Report sample size and uncertainty with any metric. "
            "A small sample cannot support broad real-world performance claims."
        ),
    }


def write_report(report: dict, path: Path | None = None) -> Path:
    target = path or RESULTS_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return target


def main() -> None:
    report = evaluate_realworld()
    write_report(report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
