"""Evaluate graph entities, relationships and graph-only versus hybrid retrieval."""

from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import median
from time import perf_counter

from .dataset import RESULTS
from .detector import findings
from .graph import build_knowledge_graph, extract_signals, retrieve_graph_context
from .privacy import redact_text
from .rag import get_rag_index, synthesize_cited_guidance

CASE_PATH = Path(__file__).resolve().parent / "knowledge" / "graph_eval.json"
OUTPUT_PATH = RESULTS / "graph_evaluation.json"


def _prf(predicted: set[str], gold: set[str]) -> dict:
    true_pos = len(predicted & gold)
    precision = true_pos / len(predicted) if predicted else (1.0 if not gold else 0.0)
    recall = true_pos / len(gold) if gold else (1.0 if not predicted else 0.0)
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "true_positive": true_pos,
        "predicted": len(predicted),
        "gold": len(gold),
    }


def _graph_only_sources(doc_boosts: dict[str, float], top_k: int) -> list[str]:
    ranked = sorted(doc_boosts.items(), key=lambda item: (-item[1], item[0]))
    return [doc_id for doc_id, score in ranked if score > 0][:top_k]


def evaluate_graph(cases_path: Path = CASE_PATH, top_k: int = 5) -> dict:
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    graph = build_knowledge_graph()
    index = get_rag_index()

    signal_scores = []
    typology_scores = []
    edge_scores = []
    retrieval = {mode: {"recall": [], "mrr": [], "latency_ms": []} for mode in (
        "hybrid", "graph_only", "hybrid_graph"
    )}

    for case in cases:
        redaction = redact_text(case["text"])
        evidence = findings(redaction.redacted_text)
        predicted_signals = set(extract_signals(
            redaction.redacted_text,
            rule_codes=[entry["code"] for entry in evidence],
            forensic_tags=redaction.forensic_tags,
            total_masked=redaction.total_masked,
        ))
        scored_signals = predicted_signals - {"privacy_redaction", "external_web_link"}
        gold_signals = set(case["gold_signals"])
        signal_scores.append(_prf(scored_signals, gold_signals))

        context = retrieve_graph_context(sorted(predicted_signals))
        predicted_typologies = {item["id"] for item in context["matched_typologies"]}
        gold_typologies = set(case["gold_typologies"])
        typology_scores.append(_prf(predicted_typologies, gold_typologies))

        predicted_edges = {
            (edge["source"], edge["target"], edge["relation"])
            for edge in context["subgraph"]["edges"]
        }
        gold_edges = {tuple(edge) for edge in case["gold_edges"]}
        edge_scores.append(_prf(
            {f"{src}|{dst}|{rel}" for src, dst, rel in predicted_edges},
            {f"{src}|{dst}|{rel}" for src, dst, rel in gold_edges},
        ))

        gold_sources = set(case["gold_sources"])
        query = redaction.redacted_text

        started = perf_counter()
        hybrid = synthesize_cited_guidance(query, top_k=top_k, mode="hybrid")
        retrieval["hybrid"]["latency_ms"].append((perf_counter() - started) * 1000.0)

        started = perf_counter()
        graph_ids = _graph_only_sources(context["doc_boosts"], top_k)
        retrieval["graph_only"]["latency_ms"].append((perf_counter() - started) * 1000.0)

        started = perf_counter()
        hybrid_graph = synthesize_cited_guidance(
            query,
            signals=predicted_signals,
            graph_boosts=context["doc_boosts"],
            top_k=top_k,
            mode="hybrid_graph",
        )
        retrieval["hybrid_graph"]["latency_ms"].append((perf_counter() - started) * 1000.0)

        mode_ids = {
            "hybrid": [source["doc_id"] for source in hybrid["sources"]],
            "graph_only": graph_ids,
            "hybrid_graph": [source["doc_id"] for source in hybrid_graph["sources"]],
        }
        for mode, retrieved in mode_ids.items():
            retrieval[mode]["recall"].append(len(gold_sources & set(retrieved)) / max(1, len(gold_sources)))
            reciprocal = 0.0
            for rank, doc_id in enumerate(retrieved, 1):
                if doc_id in gold_sources:
                    reciprocal = 1.0 / rank
                    break
            retrieval[mode]["mrr"].append(reciprocal)

    def _mean(rows: list[dict], key: str) -> float:
        return round(sum(row[key] for row in rows) / len(rows), 4)

    retrieval_summary = {}
    for mode, values in retrieval.items():
        ordered = sorted(values["latency_ms"])
        p95_idx = min(len(ordered) - 1, max(0, math.ceil(0.95 * len(ordered)) - 1))
        retrieval_summary[mode] = {
            "num_cases": len(cases),
            f"recall_at_{top_k}": round(sum(values["recall"]) / len(cases), 4),
            "mrr": round(sum(values["mrr"]) / len(cases), 4),
            "p50_latency_ms": round(median(ordered), 2),
            "p95_latency_ms": round(ordered[p95_idx], 2),
        }

    report = {
        "benchmark": "graphrag_v1",
        "case_count": len(cases),
        "graph_nodes": graph.number_of_nodes(),
        "graph_edges": graph.number_of_edges(),
        "advisory_chunks": len(index.chunks),
        "entity_signals": {
            "precision": _mean(signal_scores, "precision"),
            "recall": _mean(signal_scores, "recall"),
        },
        "typology_entities": {
            "precision": _mean(typology_scores, "precision"),
            "recall": _mean(typology_scores, "recall"),
        },
        "relationships": {
            "precision": _mean(edge_scores, "precision"),
            "recall": _mean(edge_scores, "recall"),
            "note": "Edges are scored against the retrieved investigation subgraph. Shared identifiers remain clues, not proof.",
        },
        "retrieval_comparison": retrieval_summary,
        "limitations": [
            "This graph links fraud signals, typologies, advisories and reporting actions.",
            "It is not a live employer-recruiter-vacancy identity graph.",
            "Cases are reviewed against the curated graph, not independent real-world adjudication.",
            "A shared phone, email or UPI identifier is not treated as proof of fraud.",
        ],
    }
    RESULTS.mkdir(exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(evaluate_graph(), indent=2))
