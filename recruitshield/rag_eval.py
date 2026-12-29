"""RAG benchmark v2: retrieval, extractive answer checks, latency and local cost."""

from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import median
from time import perf_counter

from .dataset import RESULTS
from .detector import findings
from .graph import extract_signals, retrieve_graph_context
from .privacy import redact_text
from .rag import load_corpus, synthesize_cited_guidance
from .rag_neural import neural_available

QUERY_PATH = Path(__file__).resolve().parent / "knowledge" / "rag_eval_v2.json"
OUTPUT_PATH = RESULTS / "rag_benchmark_v2.json"


def _dcg_at_k(relevances: list[int], k: int) -> float:
    return sum((rel / math.log2(idx + 2)) for idx, rel in enumerate(relevances[:k]))


def _answer_correct(item: dict, rag_res: dict) -> bool:
    retrieved = {source["doc_id"] for source in rag_res["sources"]}
    if not (retrieved & set(item["gold_sources"])):
        return False
    if rag_res["verification"]["citation_precision"] < 1.0:
        return False
    blob = " ".join(
        [source["excerpt"] + " " + source["action_bullet"] for source in rag_res["sources"]]
        + [claim["statement"] for claim in rag_res["grounded_guidance"]]
    ).casefold()
    return all(fact.casefold() in blob for fact in item["required_facts"])


def evaluate_rag_v2(queries_path: Path = QUERY_PATH, top_k: int = 5) -> dict:
    queries = json.loads(queries_path.read_text(encoding="utf-8"))
    known_docs = {chunk.doc_id for chunk in load_corpus()}
    for item in queries:
        missing = set(item["gold_sources"]) - known_docs
        if missing:
            raise ValueError(f"{item['id']} cites unknown sources: {sorted(missing)}")

    modes = ["sparse", "dense", "hybrid", "hybrid_graph"]
    if neural_available():
        modes.extend(["dense_neural", "hybrid_neural", "hybrid_neural_graph"])
    ablation = {}
    for mode in modes:
        recall_hits = []
        mrrs = []
        ndcgs = []
        citation_precs = []
        answer_hits = []
        latencies_ms = []
        for item in queries:
            redaction = redact_text(item["text"])
            evidence = findings(redaction.redacted_text)
            signals = extract_signals(
                redaction.redacted_text,
                rule_codes=[entry["code"] for entry in evidence],
                forensic_tags=redaction.forensic_tags,
                total_masked=redaction.total_masked,
            )
            started = perf_counter()
            graph_ctx = (
                retrieve_graph_context(signals)
                if mode == "hybrid_graph"
                else {"doc_boosts": {}, "matched_typologies": []}
            )
            rag_res = synthesize_cited_guidance(
                f"{item['question']} {redaction.redacted_text} {' '.join(signals)}",
                signals=signals if mode == "hybrid_graph" else (),
                graph_boosts=graph_ctx["doc_boosts"],
                top_k=top_k,
                mode=mode,
            )
            latencies_ms.append((perf_counter() - started) * 1000.0)

            gold = set(item["gold_sources"])
            retrieved_ids = [source["doc_id"] for source in rag_res["sources"][:top_k]]
            recall_hits.append(len(gold & set(retrieved_ids)) / max(1, len(gold)))
            reciprocal = 0.0
            for rank, doc_id in enumerate(retrieved_ids, 1):
                if doc_id in gold:
                    reciprocal = 1.0 / rank
                    break
            mrrs.append(reciprocal)
            relevances = [1 if doc_id in gold else 0 for doc_id in retrieved_ids]
            ideal = sorted([1] * min(len(gold), top_k) + [0] * max(0, top_k - len(gold)), reverse=True)
            idcg = _dcg_at_k(ideal, top_k)
            ndcgs.append(_dcg_at_k(relevances, top_k) / idcg if idcg else 0.0)
            citation_precs.append(rag_res["verification"]["citation_precision"])
            answer_hits.append(1 if _answer_correct(item, rag_res) else 0)

        ordered = sorted(latencies_ms)
        p95_idx = min(len(ordered) - 1, max(0, math.ceil(0.95 * len(ordered)) - 1))
        total_seconds = sum(latencies_ms) / 1000.0
        ablation[mode] = {
            "num_queries": len(queries),
            f"recall_at_{top_k}": round(sum(recall_hits) / len(queries), 4),
            "mrr": round(sum(mrrs) / len(queries), 4),
            f"ndcg_at_{top_k}": round(sum(ndcgs) / len(queries), 4),
            "citation_precision": round(sum(citation_precs) / len(queries), 4),
            "extractive_answer_accuracy": round(sum(answer_hits) / len(queries), 4),
            "p50_latency_ms": round(median(ordered), 2),
            "p95_latency_ms": round(ordered[p95_idx], 2),
            "total_seconds": round(total_seconds, 4),
            "external_api_cost_usd": 0.0,
            "cost_note": "Hirjo RAG runs locally. No paid embedding or generation API is called.",
        }

    report = {
        "benchmark": "rag_v2",
        "query_count": len(queries),
        "top_k": top_k,
        "answer_scoring": (
            "Extractive accuracy: a gold source must appear in the top-k results, "
            "citations must resolve, and required facts from the reviewed reference "
            "must appear in retrieved excerpts or grounded guidance. This is not LLM answer grading."
        ),
        "dense_retrieval_note": (
            "Default dense retrieval uses FAISS over SVD-projected character n-grams. "
            "It is not neural embedding retrieval."
        ),
        "neural_retrieval_note": (
            "dense_neural, hybrid_neural and hybrid_neural_graph use mean-pooled "
            "google/bert_uncased_L-2_H-128_A-2 embeddings in FAISS. "
            "The live checker still uses extractive hybrid_graph retrieval."
            if neural_available()
            else "Neural retrieval was skipped because the local BERT checkpoint is missing."
        ),
        "retrieval_ablation": ablation,
        "limitations": [
            "Questions were reviewed against the local advisory corpus, not by independent human adjudicators.",
            "Sixteen original retrieval cases remain a separate smaller benchmark.",
            "Results do not measure real-world Hirjo fraud-detection performance.",
        ],
    }
    RESULTS.mkdir(exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(evaluate_rag_v2(), indent=2))
