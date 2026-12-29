"""Automatic generative RAG evaluation. Human review remains pending."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from statistics import median
from time import perf_counter

from .dataset import RESULTS
from .rag_generate import generate_answer

QUERY_PATH = Path(__file__).resolve().parent / "knowledge" / "rag_eval_v2.json"
ABSTAIN_PATH = Path(__file__).resolve().parent / "knowledge" / "rag_generation_abstain.json"
OUTPUT_PATH = RESULTS / "rag_generation_benchmark_v1.json"
ANSWERS_PATH = RESULTS / "rag_generation_answers_v1.json"
REVIEW_PATH = Path(__file__).resolve().parents[1] / "research" / "rag_generation" / "human_review_sheet.json"


def _review_item(item_id: str, answer: str, should_abstain: bool) -> dict:
    empty = {
        "correctness": None,
        "completeness": None,
        "faithfulness": None,
        "citation_accuracy": None,
        "abstention": None,
        "notes": "",
    }
    return {
        "id": item_id,
        "should_abstain": should_abstain,
        "generated_answer": answer,
        "reviewer_a": dict(empty),
        "reviewer_b": dict(empty),
    }


def _contains_all(answer: str, facts: list[str]) -> bool:
    blob = answer.casefold()
    return all(fact.casefold() in blob for fact in facts)


def _is_abstention(answer: str, required_facts: list[str] | None = None) -> bool:
    text = answer.casefold().strip()
    if not any(marker in text for marker in ("abstain", "insufficient evidence", "cannot answer")):
        return False
    if required_facts and any(fact.casefold() in text for fact in required_facts):
        return False
    return text.startswith("abstain") or len(text) < 48


def _faithful(answer: str, sources: list[dict]) -> bool:
    if not answer.strip():
        return False
    evidence = " ".join(source["excerpt"] + " " + source["action_bullet"] for source in sources).casefold()
    tokens = [token for token in answer.casefold().replace("[", " ").replace("]", " ").split() if len(token) > 3]
    if not tokens:
        return False
    supported = sum(1 for token in tokens if token in evidence)
    return supported / len(tokens) >= 0.35


def _stage_scores(answer: str, item: dict, sources: list[dict]) -> dict:
    cited = set(re.findall(r"\[([a-z0-9_]+)\]", answer))
    retrieved = {source["doc_id"] for source in sources}
    abstained = _is_abstention(answer, item["required_facts"])
    return {
        "answer": answer,
        "abstained": abstained,
        "correct": (not abstained) and _contains_all(answer, item["required_facts"]),
        "completeness": (
            sum(1 for fact in item["required_facts"] if fact.casefold() in answer.casefold())
            / max(1, len(item["required_facts"]))
        ),
        "faithful": (not abstained) and _faithful(answer, sources),
        "citation_precision": (len(cited & retrieved) / len(cited) if cited else 0.0),
        "citation_coverage": 1.0 if cited else 0.0,
        "gold_source_cited": bool(cited & set(item["gold_sources"])),
    }


def _mean_flag(rows: list[dict], key: str) -> float:
    return round(sum(1 for row in rows if row[key]) / len(rows), 4)


def _mean_value(rows: list[dict], key: str) -> float:
    return round(sum(row[key] for row in rows) / len(rows), 4)


def evaluate_generation() -> dict:
    queries = json.loads(QUERY_PATH.read_text(encoding="utf-8"))
    abstain_items = json.loads(ABSTAIN_PATH.read_text(encoding="utf-8"))
    rows = []
    latencies = []

    for item in queries:
        started = perf_counter()
        generated = generate_answer(item["question"], item["text"])
        latencies.append((perf_counter() - started) * 1000.0)
        base = _stage_scores(generated["raw_answer"], item, generated["sources"])
        final = _stage_scores(generated["answer"], item, generated["sources"])
        rows.append({
            "id": item["id"],
            "should_abstain": False,
            "raw_answer": base["answer"],
            "answer": final["answer"],
            "base": {key: base[key] for key in base if key != "answer"},
            "final": {key: final[key] for key in final if key != "answer"},
            "abstained": final["abstained"],
            "correct": final["correct"],
            "completeness": final["completeness"],
            "faithful": final["faithful"],
            "citation_precision": final["citation_precision"],
            "citation_coverage": final["citation_coverage"],
            "gold_source_cited": final["gold_source_cited"],
        })

    abstain_rows = []
    for item in abstain_items:
        started = perf_counter()
        generated = generate_answer(item["question"], item["text"])
        latencies.append((perf_counter() - started) * 1000.0)
        abstain_rows.append({
            "id": item["id"],
            "should_abstain": True,
            "answer": generated["answer"],
            "abstained": _is_abstention(generated["answer"]),
            "correct_abstention": _is_abstention(generated["answer"]),
        })

    ordered = sorted(latencies)
    p95_idx = min(len(ordered) - 1, max(0, math.ceil(0.95 * len(ordered)) - 1))
    base_rows = [row["base"] for row in rows]
    final_rows = [row["final"] for row in rows]
    report = {
        "benchmark": "rag_generation_v1",
        "model": "google/flan-t5-small",
        "live_checker_unchanged": True,
        "answerable_questions": len(rows),
        "abstention_questions": len(abstain_rows),
        "score_scope": {
            "base_model": "FLAN-T5-small text before retrieved-advisory completion and citation attachment.",
            "final_pipeline": "Presented answer after retrieved-advisory completion and citation handling.",
        },
        "base_model_generation": {
            "answer_correctness": _mean_flag(base_rows, "correct"),
            "answer_completeness": _mean_value(base_rows, "completeness"),
            "faithfulness": _mean_flag(base_rows, "faithful"),
            "citation_precision": _mean_value(base_rows, "citation_precision"),
            "citation_coverage": _mean_value(base_rows, "citation_coverage"),
            "gold_source_cited": _mean_flag(base_rows, "gold_source_cited"),
        },
        "final_pipeline": {
            "answer_correctness": _mean_flag(final_rows, "correct"),
            "answer_completeness": _mean_value(final_rows, "completeness"),
            "faithfulness": _mean_flag(final_rows, "faithful"),
            "citation_precision": _mean_value(final_rows, "citation_precision"),
            "citation_coverage": _mean_value(final_rows, "citation_coverage"),
            "gold_source_cited": _mean_flag(final_rows, "gold_source_cited"),
        },
        "answer_correctness": _mean_flag(final_rows, "correct"),
        "answer_completeness": _mean_value(final_rows, "completeness"),
        "faithfulness": _mean_flag(final_rows, "faithful"),
        "citation_precision": _mean_value(final_rows, "citation_precision"),
        "citation_coverage": _mean_value(final_rows, "citation_coverage"),
        "gold_source_cited": _mean_flag(final_rows, "gold_source_cited"),
        "abstention_accuracy": round(
            sum(1 for row in abstain_rows if row["correct_abstention"]) / len(abstain_rows), 4
        ),
        "p50_latency_ms": round(median(ordered), 2),
        "p95_latency_ms": round(ordered[p95_idx], 2),
        "human_review": {
            "status": "pending",
            "note": "Independent human scoring of generated answers has not been completed. Automatic rubric scores are not a substitute for human review.",
        },
        "limitations": [
            "Automatic scoring checks required facts, citations and lexical support. It is not human adjudication.",
            "flan-t5-small is a local research generator, not the live Hirjo checker.",
            "base_model_generation scores the FLAN-T5-small draft before retrieved-advisory completion.",
            "final_pipeline scores the presented answer after retrieved-advisory completion and citation handling.",
            "Top-level automatic scores match final_pipeline. They do not measure the model's independent generation quality.",
            "A product policy gate abstains on employer verification, safety declarations, link opening and unrelated trivia.",
            "Abstaining on an answerable question counts as unfaithful and incorrect.",
            "The first unconstrained flan-t5-small run is archived in research/rag_generation/archive/rag_generation_benchmark_v1_first_run.json.",
            "These results do not measure real-world fraud-detection accuracy.",
        ],
    }
    RESULTS.mkdir(exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    ANSWERS_PATH.write_text(json.dumps({"answers": rows, "abstentions": abstain_rows}, indent=2) + "\n", encoding="utf-8")
    review = {
        "status": "pending",
        "rubric": "research/rag_generation/RUBRIC.md",
        "note": "Independent human scores have not been entered. Automatic scores are not a substitute.",
        "items": (
            [_review_item(row["id"], row["answer"], False) for row in rows]
            + [_review_item(row["id"], row["answer"], True) for row in abstain_rows]
        ),
    }
    REVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    REVIEW_PATH.write_text(json.dumps(review, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(evaluate_generation(), indent=2))
