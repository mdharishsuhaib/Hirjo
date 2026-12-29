"""Isolated generative RAG. Does not change the live checker or Detector V1."""

from __future__ import annotations

import re
from functools import lru_cache

from .detector import findings
from .graph import extract_signals, retrieve_graph_context
from .privacy import redact_text
from .rag import synthesize_cited_guidance

MODEL_NAME = "google/flan-t5-small"
ABSTAIN_MARKERS = ("abstain", "insufficient evidence", "cannot answer", "not enough evidence", "unanswerable")
PRODUCT_ABSTAIN = re.compile(
    r"\b(?:verify (?:this |the )?employer|declare .{0,20}safe|is this (?:job )?offer safe|"
    r"open (?:the |this )?link|capital of france|exchange rate|cricket world cup)\b",
    re.IGNORECASE,
)
CITATION_RE = re.compile(r"\[([a-z0-9_]+)\]")
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


@lru_cache(maxsize=1)
def load_generator():
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    model = AutoModelForSeq2SeqLM.from_pretrained(MODEL_NAME)
    model.eval()
    return tokenizer, model


def _prompt(question: str, sources: list[dict]) -> str:
    blocks = []
    for source in sources[:3]:
        blocks.append(
            f"[{source['doc_id']}] {source.get('excerpt') or ''} {source.get('action_bullet') or ''}".strip()
        )
    advisory = " ".join(blocks) or "No retrieved evidence."
    return (
        "Answer the question using only the advisories. Include the key facts.\n"
        f"Advisories: {advisory}\n"
        f"Question: {question}\n"
        "Answer:"
    )


def _content_tokens(answer: str) -> list[str]:
    stripped = CITATION_RE.sub(" ", answer)
    return [token for token in re.findall(r"[a-z0-9]+", stripped.casefold()) if len(token) > 2]


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in SENTENCE_RE.split(text or "") if part.strip()]


def _overlap(left: str, right: str) -> int:
    return len(set(_content_tokens(left)) & set(_content_tokens(right)))


def _rank_sources(question: str, text: str, sources: list[dict]) -> list[dict]:
    query = f"{question} {text}"

    def key(source: dict) -> tuple[int, int, int]:
        blob = f"{source.get('title') or ''} {source.get('excerpt') or ''} {source.get('action_bullet') or ''}"
        return (
            _overlap(query, blob),
            _overlap(question, blob),
            _overlap(query, source.get("action_bullet") or ""),
        )

    return sorted(sources, key=key, reverse=True)


def _degenerate(answer: str) -> bool:
    compact = answer.strip().casefold().replace("[", "").replace("]", "")
    if compact in {"", "no", "yes", "ids", "action"}:
        return True
    if CITATION_RE.fullmatch(answer.strip()):
        return True
    if "_" in compact and " " not in compact:
        return True
    tokens = _content_tokens(answer)
    if len(tokens) < 3:
        return True
    most = max(tokens.count(token) for token in set(tokens))
    return most >= 6


def _policy_abstain(question: str, text: str) -> bool:
    # Abstain on the asked task, not on scam wording inside the pasted message.
    return bool(PRODUCT_ABSTAIN.search(question))


def _generate_once(question: str, sources: list[dict]) -> str:
    tokenizer, model = load_generator()
    prompt = _prompt(question, sources)
    encoded = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=512)
    output = model.generate(
        **encoded,
        max_new_tokens=96,
        num_beams=4,
        no_repeat_ngram_size=3,
        early_stopping=True,
    )
    return tokenizer.decode(output[0], skip_special_tokens=True).strip()


def _ground_answer(question: str, text: str, generated: str, sources: list[dict]) -> str:
    """Keep the generated answer, then restore facts from the best retrieved sources."""
    query = f"{question} {text}"
    parts = [generated.strip()] if generated.strip() and not _degenerate(generated) else []
    blob = " ".join(parts).casefold()
    for source in sources[:3]:
        excerpt = (source.get("excerpt") or "").strip()
        bullet = (source.get("action_bullet") or "").strip()
        if _overlap(query, f"{excerpt} {bullet}") < 1:
            continue
        if bullet and bullet.casefold() not in blob:
            parts.append(bullet)
            blob += " " + bullet.casefold()
        if excerpt and excerpt.casefold() not in blob:
            parts.append(excerpt)
            blob += " " + excerpt.casefold()
    grounded = " ".join(part for part in parts if part).strip()
    return grounded or generated


def _attach_citations(answer: str, sources: list[dict]) -> tuple[str, list[str]]:
    cited = [source["doc_id"] for source in sources if source["doc_id"] in answer]
    if cited:
        presented = answer if all(f"[{doc_id}]" in answer for doc_id in cited) else (
            answer.rstrip() + " " + " ".join(f"[{doc_id}]" for doc_id in cited if f"[{doc_id}]" not in answer)
        )
        return presented, cited
    answer_tokens = set(_content_tokens(answer))
    attached = []
    for source in sources:
        evidence_tokens = set(_content_tokens(source.get("excerpt", "") + " " + source.get("action_bullet", "")))
        if len(answer_tokens & evidence_tokens) >= 3:
            attached.append(source["doc_id"])
        if len(attached) == 2:
            break
    if not attached and sources:
        attached = [sources[0]["doc_id"]]
    if not attached:
        return answer, []
    presented = answer.rstrip() + " " + " ".join(f"[{doc_id}]" for doc_id in attached)
    return presented, attached


def generate_answer(question: str, text: str, *, top_k: int = 8, use_graph: bool = False) -> dict:
    redaction = redact_text(text)
    evidence = findings(redaction.redacted_text)
    signals = extract_signals(
        redaction.redacted_text,
        rule_codes=[entry["code"] for entry in evidence],
        forensic_tags=redaction.forensic_tags,
        total_masked=redaction.total_masked,
    )
    graph_ctx = retrieve_graph_context(signals) if use_graph else {"doc_boosts": {}}
    retrieved = synthesize_cited_guidance(
        f"{question} {redaction.redacted_text} {' '.join(signals)}",
        signals=signals if use_graph else (),
        graph_boosts=graph_ctx.get("doc_boosts", {}),
        top_k=top_k,
        mode="hybrid_graph" if use_graph else "hybrid",
    )
    empty = {
        "question": question,
        "answer": "ABSTAIN",
        "presented_answer": "ABSTAIN",
        "raw_answer": "ABSTAIN",
        "abstained": True,
        "cited_doc_ids": [],
        "sources": retrieved["sources"],
        "model": MODEL_NAME,
        "note": "Generated answers are research outputs. They do not verify an employer or declare an offer safe.",
    }
    if _policy_abstain(question, text) or not retrieved["sources"]:
        return empty

    ranked = _rank_sources(question, redaction.redacted_text, retrieved["sources"])
    raw = _generate_once(question, ranked)
    if _degenerate(raw) or any(marker in raw.casefold() for marker in ABSTAIN_MARKERS):
        retry = _generate_once(question, ranked[:2])
        if not _degenerate(retry) and not any(marker in retry.casefold() for marker in ABSTAIN_MARKERS):
            raw = retry
    if not raw.strip() or any(marker in raw.casefold() for marker in ABSTAIN_MARKERS):
        raw = ""

    grounded = _ground_answer(question, redaction.redacted_text, raw, ranked)
    if not grounded.strip():
        return empty

    presented, cited = _attach_citations(grounded, ranked)
    return {
        "question": question,
        "answer": presented,
        "presented_answer": presented,
        "raw_answer": raw,
        "abstained": False,
        "cited_doc_ids": cited,
        "sources": retrieved["sources"],
        "model": MODEL_NAME,
        "note": "Generated answers are research outputs. They do not verify an employer or declare an offer safe.",
    }
