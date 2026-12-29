"""Investigative entity graph over a labeled corpus. Shared identifiers are clues, not proof."""

from __future__ import annotations

import re
from collections import defaultdict

EMAIL_RE = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[a-z]{2,}", re.IGNORECASE)
UPI_RE = re.compile(r"\b[\w.+-]+@(?:okaxis|okhdfcbank|okicici|oksbi|ybl|ibl|axl|paytm|upi)\b", re.IGNORECASE)
PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d[ -]?){9,14}\d(?!\d)")
EMPLOYER_RE = re.compile(
    r"\b(Northstar(?: Technologies)?|Apex Digital|Vertex Systems|Helio Labs|Cedar Analytics)\b",
    re.IGNORECASE,
)


def extract_entities(text: str) -> dict[str, list[str]]:
    upi = sorted({item.lower() for item in UPI_RE.findall(text)})
    emails = sorted({item.lower() for item in EMAIL_RE.findall(text) if item.lower() not in upi})
    phones = sorted({re.sub(r"\D", "", item) for item in PHONE_RE.findall(text)})
    employers = sorted({item.lower() for item in EMPLOYER_RE.findall(text)})
    return {"email": emails, "upi": upi, "phone": phones, "employer": employers}


def clues_in_text(text: str) -> list[dict]:
    """Return redacted relationship clues found inside one pasted bundle."""
    entities = extract_entities(text)
    clues = []
    if len(entities["employer"]) >= 2 and (entities["upi"] or entities["phone"] or entities["email"]):
        kinds = [kind for kind in ("upi", "phone", "email") if entities[kind]]
        clues.append({
            "kind": kinds[0],
            "claimed_employers": entities["employer"],
            "relation": "SHARES_PAYMENT_OR_CONTACT",
            "confidence": "investigative_clue",
            "note": "A shared identifier is an investigative clue, not proof that the organizations are connected fraudulently.",
        })
    return clues


def shared_identifier_clues(cases: list[dict]) -> list[dict]:
    """Find identifiers reused across cases that claim different employers."""
    index: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for case in cases:
        entities = extract_entities(case["text"])
        employers = entities["employer"] or ["unspecified"]
        for kind in ("email", "upi", "phone"):
            for value in entities[kind]:
                index[(kind, value)].append({
                    "case_id": case["case_id"],
                    "employers": employers,
                    "ground_truth": case["ground_truth"],
                })
    clues = []
    for (kind, value), hits in sorted(index.items()):
        employers = sorted({employer for hit in hits for employer in hit["employers"]})
        case_ids = sorted({hit["case_id"] for hit in hits})
        if len(case_ids) < 2 and len(employers) < 2:
            continue
        if len(employers) < 2 and kind != "upi":
            continue
        clues.append({
            "kind": kind,
            "value_redacted": f"[{kind.upper()}]",
            "case_ids": case_ids,
            "claimed_employers": employers,
            "relation": "SHARES_PAYMENT_OR_CONTACT",
            "confidence": "investigative_clue",
            "note": "A shared identifier is an investigative clue, not proof that the organizations are connected fraudulently.",
        })
    return clues
