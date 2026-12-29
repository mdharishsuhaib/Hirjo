"""Hirjo Detector V2. Development path that preserves V1 classification decisions."""

from __future__ import annotations

from .detector_v1 import inspect as inspect_v1

THREE_QUESTIONS = (
    {
        "id": "employer",
        "question": "Is the employer authentic?",
        "verified": False,
    },
    {
        "id": "recruiter",
        "question": "Is the recruiter authorized?",
        "verified": False,
    },
    {
        "id": "opportunity",
        "question": "Is the specific vacancy, offer or request genuine?",
        "verified": False,
    },
)


def inspect(text: str, *, rules_only: bool = False) -> dict:
    report = inspect_v1(text, rules_only=rules_only)
    investigation = dict(report.get("investigation") or {})
    investigation["three_questions"] = [dict(item) for item in THREE_QUESTIONS]
    investigation["clue_note"] = (
        "Shared phone numbers, domains and UPI identifiers are clues, not proof."
    )
    investigation["independence_note"] = (
        "A genuine employer does not automatically establish that the recruiter or offer is genuine."
    )
    report["investigation"] = investigation
    report["detector_version"] = "v2"
    report["baseline_version"] = "v1"
    report["never_declared_safe"] = True
    report["classification_source"] = "v1_preserved"
    return report
