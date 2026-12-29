"""Reproducible benchmark & ablation study across classifiers, RAG modes, and graph retrieval."""

from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import median
from time import perf_counter

from .dataset import ARTIFACTS, RESULTS, prepare
from .detector import findings
from .graph import extract_signals, retrieve_graph_context
from .privacy import redact_text
from .rag import synthesize_cited_guidance
from .train import ARMS, metrics

EVAL_QUERIES_PATH = Path(__file__).resolve().parent / "knowledge" / "eval_queries.json"


def evaluate_rules_on_emscad() -> dict:
    """Evaluate deterministic fee/secret triage rules on the grouped EMSCAD holdouts."""
    parts = prepare()
    dataset = json.loads((RESULTS / "dataset.json").read_text(encoding="utf-8"))
    report = {"arm": "rules_only", "split_sha256": dataset["split_sha256"], "threshold": 0.5}
    for split_name in ("validation", "test"):
        rows = parts[split_name]
        labels = [row.label for row in rows]
        start = perf_counter()
        scores = [1.0 if findings(row.text) else 0.0 for row in rows]
        elapsed = perf_counter() - start
        report[split_name] = metrics(labels, scores, 0.5)
        report[split_name]["batch_seconds"] = round(elapsed, 3)
    return report


def _dcg_at_k(relevances: list[int], k: int) -> float:
    return sum((rel / math.log2(idx + 2)) for idx, rel in enumerate(relevances[:k]))


def evaluate_rag_and_graph_ablation(queries_path: Path = EVAL_QUERIES_PATH, top_k: int = 3) -> dict:
    """Run controlled ablation over retrieval architectures: sparse, dense, hybrid, hybrid_graph."""
    queries = json.loads(queries_path.read_text(encoding="utf-8"))
    modes = ("sparse", "dense", "hybrid", "hybrid_graph")
    ablation = {}

    for mode in modes:
        recall_hits = []
        mrrs = []
        ndcgs = []
        citation_precs = []
        citation_covs = []
        latencies_ms = []
        typology_hits = []
        typology_total = 0

        for item in queries:
            redaction = redact_text(item["text"])
            ev = findings(redaction.redacted_text)
            signals = extract_signals(
                redaction.redacted_text,
                rule_codes=[e["code"] for e in ev],
                forensic_tags=redaction.forensic_tags,
                total_masked=redaction.total_masked,
            )
            t0 = perf_counter()
            graph_ctx = retrieve_graph_context(signals) if mode == "hybrid_graph" else {"doc_boosts": {}, "matched_typologies": []}
            rag_res = synthesize_cited_guidance(
                f"{redaction.redacted_text} {' '.join(signals)}",
                signals=signals if mode == "hybrid_graph" else (),
                graph_boosts=graph_ctx["doc_boosts"],
                top_k=top_k,
                mode=mode,
            )
            latencies_ms.append((perf_counter() - t0) * 1000.0)

            gold = set(item["gold_sources"])
            retrieved_ids = [s["doc_id"] for s in rag_res["sources"][:top_k]]
            recall_hits.append(len(gold & set(retrieved_ids)) / max(1, len(gold)))

            rr = 0.0
            for rank_idx, doc_id in enumerate(retrieved_ids, 1):
                if doc_id in gold:
                    rr = 1.0 / rank_idx
                    break
            mrrs.append(rr)

            rels = [1 if doc_id in gold else 0 for doc_id in retrieved_ids]
            ideal_rels = sorted([1] * min(len(gold), top_k) + [0] * max(0, top_k - len(gold)), reverse=True)
            idcg = _dcg_at_k(ideal_rels, top_k)
            ndcgs.append(_dcg_at_k(rels, top_k) / idcg if idcg > 0 else 0.0)

            ver = rag_res["verification"]
            citation_precs.append(ver["citation_precision"])
            citation_covs.append(ver["citation_coverage"])

            if item.get("gold_typology"):
                typology_total += 1
                matched_ids = [t["id"] for t in graph_ctx.get("matched_typologies", [])]
                typology_hits.append(1 if item["gold_typology"] in matched_ids else 0)

        sorted_lat = sorted(latencies_ms)
        p95_idx = min(len(sorted_lat) - 1, max(0, math.ceil(0.95 * len(sorted_lat)) - 1))
        ablation[mode] = {
            "num_queries": len(queries),
            f"recall_at_{top_k}": round(sum(recall_hits) / len(queries), 4),
            "mrr": round(sum(mrrs) / len(queries), 4),
            f"ndcg_at_{top_k}": round(sum(ndcgs) / len(queries), 4),
            "citation_precision": round(sum(citation_precs) / len(queries), 4),
            "citation_coverage": round(sum(citation_covs) / len(queries), 4),
            "typology_recall": round(sum(typology_hits) / typology_total, 4) if typology_total else None,
            "p50_latency_ms": round(median(sorted_lat), 2),
            "p95_latency_ms": round(sorted_lat[p95_idx], 2),
        }

    # Evaluate rule detection precision/recall on the curated scenario suite
    tp = fp = fn = tn = 0
    for item in queries:
        pred_high = bool(findings(redact_text(item["text"]).redacted_text))
        actual_high = item["expected_risk"] == "High Risk"
        if pred_high and actual_high:
            tp += 1
        elif pred_high and not actual_high:
            fp += 1
        elif not pred_high and actual_high:
            fn += 1
        else:
            tn += 1

    return {
        "eval_queries": len(queries),
        "top_k": top_k,
        "retrieval_ablation": ablation,
        "scenario_rule_triage": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
    }


def run_all() -> dict:
    """Collect classifier benchmarks and run RAG + Graph ablation study."""
    RESULTS.mkdir(exist_ok=True)
    classifiers = {}
    if (RESULTS / "dataset.json").exists() and Path("data/fake_job_postings.csv").exists():
        rules_report = evaluate_rules_on_emscad()
        (RESULTS / "rules_only.json").write_text(json.dumps(rules_report, indent=2) + "\n", encoding="utf-8")
        classifiers["rules_only"] = rules_report

    for arm in ARMS:
        result_file = RESULTS / f"{arm}.json"
        if result_file.exists():
            classifiers[arm] = json.loads(result_file.read_text(encoding="utf-8"))

    ablation = evaluate_rag_and_graph_ablation()
    summary = {
        "classifiers": classifiers,
        "ablation": ablation,
    }
    (RESULTS / "ablation_study.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    output = run_all()
    print(json.dumps(output["ablation"], indent=2))
