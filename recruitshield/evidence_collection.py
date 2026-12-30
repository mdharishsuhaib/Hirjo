"""Collect and review independent real-world evidence. No detector changes."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .evidence_validation import ALLOWED_LABELS, CORPUS_PATH, validate_case
from .privacy import redact_text

ROOT = Path(__file__).resolve().parent
INBOX_PATH = ROOT / "knowledge" / "evidence_inbox.json"
BATCH2_PATH = ROOT / "knowledge" / "evidence_inbox_batch2.json"
AUDIT_PATH = ROOT.parent / "results" / "evidence_audit.json"

PENDING_NOTE = (
    "Public cases have been collected and are waiting for two independent reviewer labels. "
    "Real-world performance has not been measured."
)
MIN_NOTE_CHARS = 12


def load_inbox(path: Path | None = None) -> dict:
    target = path or INBOX_PATH
    if not target.exists():
        return {"status": "not_collected", "cases": []}
    return json.loads(target.read_text(encoding="utf-8"))


def load_batch2(path: Path | None = None) -> dict:
    target = path or BATCH2_PATH
    if not target.exists():
        return {"status": "not_collected", "cases": []}
    return json.loads(target.read_text(encoding="utf-8"))


def review_queue_cases() -> list[dict]:
    return list(load_inbox().get("cases") or []) + list(load_batch2().get("cases") or [])


def _locate_writable_inbox(case_id: str) -> tuple[dict, Path]:
    primary = load_inbox()
    if any(item.get("case_id") == case_id for item in primary.get("cases") or []):
        return primary, INBOX_PATH
    batch = load_batch2()
    if any(item.get("case_id") == case_id for item in batch.get("cases") or []):
        return batch, BATCH2_PATH
    raise ValueError(f"Unknown case {case_id}.")


def save_inbox(inbox: dict, path: Path | None = None) -> Path:
    target = path or INBOX_PATH
    target.write_text(json.dumps(inbox, indent=2) + "\n", encoding="utf-8")
    return target


def redact_case_text(text: str) -> str:
    return redact_text(text).redacted_text


def _clean_note(value: str, field: str) -> str:
    cleaned = redact_case_text(str(value or "")).strip()
    if len(cleaned) < MIN_NOTE_CHARS:
        raise ValueError(f"{field} must record the reviewer's reasoning or supporting evidence.")
    return cleaned[:2000]


def _reviews(case: dict) -> list[dict]:
    return list(case.get("reviews") or [])


def _labels_disagree(reviews: list[dict]) -> bool:
    return len(reviews) >= 2 and len({item["label"] for item in reviews[:2]}) > 1


def case_review_state(case: dict) -> str:
    reviews = _reviews(case)
    if len({item["reviewer_id"] for item in reviews}) < 2:
        return "pending_review"
    if _labels_disagree(reviews) and not case.get("adjudication"):
        return "awaiting_adjudication"
    return "reviewed"


def inbox_status(inbox: dict | None = None) -> dict:
    data = inbox if inbox is not None else load_inbox()
    cases = data.get("cases") or []
    pending = [case for case in cases if case_review_state(case) == "pending_review"]
    awaiting = [case for case in cases if case_review_state(case) == "awaiting_adjudication"]
    reviewed = [case for case in cases if case_review_state(case) == "reviewed"]
    if pending:
        status = "collected_pending_review"
    elif awaiting:
        status = "awaiting_adjudication"
    elif reviewed:
        status = "reviewed"
    else:
        status = "not_collected"
    return {
        "status": status,
        "collected_count": len(cases),
        "pending_review_count": len(pending),
        "awaiting_adjudication_count": len(awaiting),
        "reviewed_count": len(reviewed),
        "scored": False,
        "note": PENDING_NOTE if cases else "No independently documented cases have been collected.",
    }


def public_case(case: dict, reviewer_id: str | None = None) -> dict:
    reviews = _reviews(case)
    own = next((item for item in reviews if item.get("reviewer_id") == reviewer_id), None)
    state = case_review_state(case)
    payload = {
        "case_id": case["case_id"],
        "campaign_id": case["campaign_id"],
        "source_url": case["source_url"],
        "source_title": case.get("source_title") or "Recruitment communication",
        "source_authority": case.get("source_authority"),
        "publication_date": case["publication_date"],
        "retrieved_date": case["retrieved_date"],
        "redacted_text": case["redacted_text"],
        "review_count": len(reviews),
        "review_state": state,
        "your_label": own["label"] if own else None,
        "your_reasoning": own.get("reasoning") if own else None,
        "hirjo_output_hidden": True,
        "other_reviewer_hidden": True,
    }
    adjudication = case.get("adjudication")
    if (
        state == "awaiting_adjudication"
        and reviewer_id
        and reviewer_id not in {item["reviewer_id"] for item in reviews}
    ):
        payload["adjudication_packet"] = {
            "labels": [item["label"] for item in reviews[:2]],
            "reasonings": [item.get("reasoning") for item in reviews[:2]],
            "supporting_evidence": [item.get("supporting_evidence") for item in reviews[:2]],
            "hirjo_output_hidden": True,
        }
    if adjudication and reviewer_id == adjudication.get("adjudicator_id"):
        payload["your_adjudication"] = adjudication.get("label")
    return payload


def _append_audit(event: dict, path: Path | None = None) -> None:
    target = path or AUDIT_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    records = []
    if target.exists():
        records = json.loads(target.read_text(encoding="utf-8"))
    records.append(event)
    target.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")


def record_review(
    case_id: str,
    reviewer_id: str,
    label: str,
    reasoning: str,
    supporting_evidence: str,
    inbox: dict | None = None,
    path: Path | None = None,
    audit_path: Path | None = None,
) -> dict:
    if not reviewer_id or not str(reviewer_id).strip():
        raise ValueError("A reviewer identifier is required.")
    if label not in ALLOWED_LABELS:
        raise ValueError(f"Label must be one of {sorted(ALLOWED_LABELS)}.")
    save_path = path
    if inbox is not None:
        data = inbox
    elif path is not None:
        data = load_inbox(path)
    else:
        data, save_path = _locate_writable_inbox(case_id)
    case = next((item for item in data.get("cases") or [] if item["case_id"] == case_id), None)
    if case is None:
        raise ValueError(f"Unknown case {case_id}.")
    reviews = case.setdefault("reviews", [])
    reviewer_id = reviewer_id.strip()
    if any(item["reviewer_id"] == reviewer_id for item in reviews):
        raise ValueError("This reviewer has already labelled the case.")
    if len({item["reviewer_id"] for item in reviews}) >= 2:
        raise ValueError("This case already has two independent reviews.")
    reviews.append({
        "reviewer_id": reviewer_id,
        "label": label,
        "reasoning": _clean_note(reasoning, "Reasoning"),
        "supporting_evidence": _clean_note(supporting_evidence, "Supporting evidence"),
        "reviewed_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "saw_hirjo_output": False,
        "saw_other_review": False,
    })
    if inbox is None:
        save_inbox(data, save_path)
        _append_audit({
            "event": "review_recorded",
            "case_id": case_id,
            "reviewer_id": reviewer_id,
            "label": label,
            "review_state": case_review_state(case),
            "recorded_at_utc": reviews[-1]["reviewed_at_utc"],
        }, audit_path)
    return public_case(case, reviewer_id)


def record_adjudication(
    case_id: str,
    adjudicator_id: str,
    label: str,
    reasoning: str,
    inbox: dict | None = None,
    path: Path | None = None,
    audit_path: Path | None = None,
) -> dict:
    if not adjudicator_id or not str(adjudicator_id).strip():
        raise ValueError("An adjudicator identifier is required.")
    if label not in ALLOWED_LABELS:
        raise ValueError(f"Label must be one of {sorted(ALLOWED_LABELS)}.")
    save_path = path
    if inbox is not None:
        data = inbox
    elif path is not None:
        data = load_inbox(path)
    else:
        data, save_path = _locate_writable_inbox(case_id)
    case = next((item for item in data.get("cases") or [] if item["case_id"] == case_id), None)
    if case is None:
        raise ValueError(f"Unknown case {case_id}.")
    reviews = _reviews(case)
    adjudicator_id = adjudicator_id.strip()
    if case_review_state(case) != "awaiting_adjudication":
        raise ValueError("Only disagreed cases can be adjudicated.")
    if adjudicator_id in {item["reviewer_id"] for item in reviews}:
        raise ValueError("The adjudicator must be independent of the two original reviewers.")
    case["adjudication"] = {
        "adjudicator_id": adjudicator_id,
        "label": label,
        "reasoning": _clean_note(reasoning, "Adjudication reasoning"),
        "adjudicated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "saw_hirjo_output": False,
    }
    if inbox is None:
        save_inbox(data, save_path)
        _append_audit({
            "event": "adjudication_recorded",
            "case_id": case_id,
            "adjudicator_id": adjudicator_id,
            "label": label,
            "recorded_at_utc": case["adjudication"]["adjudicated_at_utc"],
        }, audit_path)
    return public_case(case, adjudicator_id)


def _final_label(case: dict) -> tuple[str, str | None]:
    reviews = _reviews(case)
    labels = [item["label"] for item in reviews[:2]]
    if len(set(labels)) == 1:
        return labels[0], None
    adjudication = case.get("adjudication") or {}
    if adjudication.get("label") in ALLOWED_LABELS:
        return adjudication["label"], adjudication.get("reasoning")
    return "unresolved", "Reviewers disagreed. The case stays unresolved until a documented adjudication."


def promote_reviewed_cases(
    inbox: dict | None = None,
    corpus_path: Path | None = None,
    inbox_path: Path | None = None,
) -> dict:
    data = inbox if inbox is not None else load_inbox(inbox_path)
    promoted = []
    for case in data.get("cases") or []:
        if case_review_state(case) != "reviewed":
            continue
        reviews = _reviews(case)
        reviewers = [item["reviewer_id"] for item in reviews]
        label, note = _final_label(case)
        promoted.append({
            "case_id": case["case_id"].replace("RW-P-", "RW-"),
            "is_synthetic": False,
            "campaign_id": case["campaign_id"],
            "source_url": case["source_url"],
            "publication_date": case["publication_date"],
            "retrieved_date": case["retrieved_date"],
            "redacted_text": case["redacted_text"],
            "pii_removed": True,
            "reviewers": reviewers[:2],
            "reviewer_labels": [item["label"] for item in reviews[:2]],
            "adjudicated_label": label,
            "adjudication_note": note,
            "split": case.get("proposed_split", "holdout"),
        })
    errors = []
    for case in promoted:
        errors.extend(validate_case(case))
    if errors:
        raise ValueError("; ".join(errors))
    corpus = {
        "status": "reviewed" if promoted else "not_collected",
        "synthetic_only": False,
        "separate_from_synthetic_benchmark": True,
        "note": (
            "Reviewed real-world cases only. Synthetic metrics remain a separate benchmark. "
            "A small sample cannot support broad real-world performance claims."
            if promoted
            else "No independently documented real-world cases have been collected or reviewed."
        ),
        "cases": promoted,
    }
    target = corpus_path or CORPUS_PATH
    if inbox is None:
        target.write_text(json.dumps(corpus, indent=2) + "\n", encoding="utf-8")
    return corpus


def main() -> None:
    print(json.dumps(inbox_status(), indent=2))


if __name__ == "__main__":
    main()
