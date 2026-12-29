"""Research-only evidence-backed graph edges. Does not change the live checker."""

from __future__ import annotations

import re

from .detector import findings
from .graph import EDGES, extract_signals
from .privacy import redact_text
from .rag import synthesize_cited_guidance
from .threats import match_threats

GRAPH_SIGNAL_CODES = {edge[0][4:] for edge in EDGES if edge[0].startswith("sig:")}
IDENTIFIER_ONLY = {"upi_handle_present", "free_webmail_contact", "privacy_redaction", "external_web_link"}
FORBIDDEN_RELATIONS = {"SAME_AS", "AFFILIATED_WITH", "SAME_ENTITY"}
PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d[ -]?){9,14}\d(?!\d)")
UPI_RE = re.compile(r"\b[\w.+-]+@(?:okaxis|okhdfcbank|okicici|oksbi|ybl|ibl|axl|paytm|upi)\b", re.IGNORECASE)
DOMAIN_RE = re.compile(r"\b(?:https?://|www\.)\S+|\b[\w.+-]+@[\w.-]+\.[a-z]{2,}", re.IGNORECASE)
ANCHOR_RELATIONS = {
    "INDICATES",
    "CHANNELS",
    "OBFUSCATES",
    "EXPLOITS",
    "LURES_WITH",
    "PAYMENT_RAIL",
    "CORROBORATES",
}
# Research-only extractors for development misses. Live detector rules stay frozen.
RESEARCH_PATTERNS = {
    "fee_request": re.compile(
        r"\b(?:training\s+kit|laptop\s+security|kit)\s+(?:deposit|fee|charge)\b",
        re.IGNORECASE,
    ),
    "software_install": re.compile(
        r"\b(?:install|download)\b.{0,40}\b(?:anydesk|teamviewer|remote\s+desktop)\b",
        re.IGNORECASE,
    ),
    "personal_account_transfer": re.compile(
        r"\b(?:receive|accept)\b.{0,50}\b(?:payments?|funds|money)\b.{0,40}\bpersonal account\b",
        re.IGNORECASE,
    ),
}
PRIMARY_CITES = {}
for source, target, relation in EDGES:
    if relation == "CITES" and source.startswith("typ:") and source not in PRIMARY_CITES:
        PRIMARY_CITES[source] = target


def research_signals(text: str) -> dict:
    """Extract investigation signals for research evaluation only."""
    redaction = redact_text(text)
    evidence = findings(redaction.redacted_text)
    high, review = match_threats(redaction.redacted_text, redaction.forensic_tags)
    explicit = {entry["code"] for entry in evidence}
    explicit.update(entry["code"] for entry in high)
    explicit.update(entry["code"] for entry in review)
    for code, pattern in RESEARCH_PATTERNS.items():
        if pattern.search(redaction.redacted_text):
            explicit.add(code)
    forensic = set(redaction.forensic_tags)
    live = set(extract_signals(
        redaction.redacted_text,
        rule_codes=[entry["code"] for entry in evidence],
        forensic_tags=redaction.forensic_tags,
        total_masked=redaction.total_masked,
    ))
    scored = ((explicit | forensic | live) & GRAPH_SIGNAL_CODES) - {"privacy_redaction"}
    identifier_hits = {
        "phone": bool(PHONE_RE.search(text)),
        "upi": bool(UPI_RE.search(text)) or "upi_handle_present" in scored,
        "domain": bool(DOMAIN_RE.search(text)),
    }
    return {
        "redacted_text": redaction.redacted_text,
        "signals": sorted(scored),
        "explicit_signals": sorted(explicit & GRAPH_SIGNAL_CODES),
        "forensic_signals": sorted(forensic & GRAPH_SIGNAL_CODES),
        "identifier_only": bool(scored) and scored <= IDENTIFIER_ONLY,
        "identifier_hits": identifier_hits,
    }


def identifier_clues(text: str, extracted: dict | None = None) -> list[dict]:
    """Shared identifiers are inferred clues, never identity or affiliation edges."""
    extracted = extracted or research_signals(text)
    clues = []
    for kind, present in (extracted.get("identifier_hits") or {}).items():
        if not present:
            continue
        clues.append({
            "source": f"contact:{kind}",
            "target": "case:current",
            "relation": "CONTACT_CASE_ASSOCIATION",
            "relationship_type": "CONTACT_CASE_ASSOCIATION",
            "evidence_source": "shared_identifier_clue",
            "supporting_text": extracted.get("redacted_text", "")[:240],
            "confidence": 0.40,
            "documented": False,
            "inferred": True,
        })
    return clues


def _confidence(signal: str, extracted: dict) -> float:
    if signal in extracted["explicit_signals"]:
        return 0.95
    if signal in extracted["forensic_signals"]:
        return 0.70
    return 0.60


def _retrieved_doc_ids(text: str) -> set[str]:
    retrieved = synthesize_cited_guidance(text, top_k=5, mode="hybrid")
    return {source["doc_id"] for source in retrieved["sources"]}


def documented_edges_for_signals(
    signals: list[str],
    extracted: dict | None = None,
    min_confidence: float = 0.0,
    *,
    anchor_only: bool = True,
    cites_policy: str = "retrieved",
    retrieved_doc_ids: set[str] | None = None,
) -> list[dict]:
    """Emit documented, case-supported edges. Schema neighbours stay uninferred."""
    extracted = extracted or {
        "signals": signals,
        "explicit_signals": signals,
        "forensic_signals": [],
        "redacted_text": "",
        "identifier_only": set(signals) <= IDENTIFIER_ONLY,
    }
    signal_set = set(signals)
    candidate_edges = []
    anchored_typologies = set()
    reached_typologies = set()

    for source, target, relation in EDGES:
        if relation in FORBIDDEN_RELATIONS or not source.startswith("sig:"):
            continue
        signal = source[4:]
        if signal not in signal_set or signal == "privacy_redaction":
            continue
        if extracted.get("identifier_only") and signal in IDENTIFIER_ONLY:
            confidence = min(_confidence(signal, extracted), 0.40)
        else:
            confidence = _confidence(signal, extracted)
        if confidence < min_confidence:
            continue
        if target.startswith("typ:"):
            reached_typologies.add(target)
            if relation in ANCHOR_RELATIONS:
                anchored_typologies.add(target)
        candidate_edges.append((source, target, relation, confidence, signal))

    supported_typologies = anchored_typologies if anchor_only else reached_typologies
    edges = []
    for source, target, relation, confidence, signal in candidate_edges:
        if target.startswith("typ:") and target not in supported_typologies:
            continue
        if relation == "MONETIZES" and target not in supported_typologies:
            continue
        edges.append({
            "source": source,
            "target": target,
            "relation": relation,
            "relationship_type": relation,
            "evidence_source": "message_signal",
            "supporting_text": extracted.get("redacted_text", "")[:240],
            "confidence": confidence,
            "documented": True,
            "inferred": False,
        })

    retrieved_doc_ids = retrieved_doc_ids or set()
    for source, target, relation in EDGES:
        if relation != "CITES" or source not in supported_typologies:
            continue
        doc_id = target[4:] if target.startswith("src:") else target
        if cites_policy == "none":
            continue
        if cites_policy == "primary" and PRIMARY_CITES.get(source) != target:
            continue
        if cites_policy == "retrieved" and doc_id not in retrieved_doc_ids:
            continue
        if cites_policy == "primary_retrieved":
            if PRIMARY_CITES.get(source) != target or doc_id not in retrieved_doc_ids:
                continue
        edges.append({
            "source": source,
            "target": target,
            "relation": relation,
            "relationship_type": relation,
            "evidence_source": "retrieved_advisory" if cites_policy == "retrieved" else "primary_typology_citation",
            "supporting_text": extracted.get("redacted_text", "")[:240],
            "confidence": 0.90,
            "documented": True,
            "inferred": False,
        })
    return edges


def predict_case_edges(
    text: str,
    min_confidence: float = 0.0,
    *,
    anchor_only: bool = True,
    cites_policy: str = "retrieved",
) -> dict:
    extracted = research_signals(text)
    retrieved = (
        _retrieved_doc_ids(extracted["redacted_text"])
        if cites_policy in {"retrieved", "primary_retrieved"}
        else set()
    )
    edges = documented_edges_for_signals(
        extracted["signals"],
        extracted,
        min_confidence=min_confidence,
        anchor_only=anchor_only,
        cites_policy=cites_policy,
        retrieved_doc_ids=retrieved,
    )
    extracted["retrieved_doc_ids"] = sorted(retrieved)
    inferred = identifier_clues(text, extracted)
    return {
        "extraction": extracted,
        "edges": edges,
        "documented_edges": edges,
        "inferred_edges": inferred,
        "forbidden_relations_emitted": [
            edge["relation"] for edge in edges + inferred if edge["relation"] in FORBIDDEN_RELATIONS
        ],
    }


def gold_edges_for_signals(gold_signals: list[str]) -> list[list[str]]:
    """Secondary expanded neighbourhood. Not the reviewed case gold set."""
    extracted = {
        "signals": gold_signals,
        "explicit_signals": gold_signals,
        "forensic_signals": [],
        "redacted_text": "",
        "identifier_only": set(gold_signals) <= IDENTIFIER_ONLY,
    }
    return [
        [edge["source"], edge["target"], edge["relation"]]
        for edge in documented_edges_for_signals(
            gold_signals,
            extracted,
            min_confidence=0.0,
            anchor_only=False,
            cites_policy="all",
        )
    ]
