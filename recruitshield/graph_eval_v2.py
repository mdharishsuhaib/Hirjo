"""GraphRAG v2: reviewed case edges, development tuning, untouched holdout."""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from time import perf_counter

from .dataset import RESULTS
from .detector import findings
from .graph import build_knowledge_graph, extract_signals, retrieve_graph_context
from .graph_relations import predict_case_edges
from .privacy import redact_text
from .rag import synthesize_cited_guidance

CASE_PATH = Path(__file__).resolve().parent / "knowledge" / "graph_eval.json"
OUTPUT_PATH = RESULTS / "graph_evaluation_v2.json"
THRESHOLDS = (0.50, 0.65, 0.80, 0.90)
POLICIES = (
    {"anchor_only": True, "cites_policy": "retrieved"},
    {"anchor_only": True, "cites_policy": "primary"},
    {"anchor_only": True, "cites_policy": "primary_retrieved"},
    {"anchor_only": True, "cites_policy": "none"},
    {"anchor_only": False, "cites_policy": "retrieved"},
)


def _split_name(case: dict) -> str:
    split = case.get("split")
    if split not in {"development", "holdout"}:
        raise ValueError(f"{case.get('id')}: split must be development or holdout")
    if not case.get("campaign_id"):
        raise ValueError(f"{case.get('id')}: campaign_id is required as a grouping key")
    return split


def _campaign_split_report(cases: list[dict]) -> dict:
    campaigns = defaultdict(lambda: {"case_ids": [], "splits": set()})
    for case in cases:
        campaign_id = case["campaign_id"]
        campaigns[campaign_id]["case_ids"].append(case["id"])
        campaigns[campaign_id]["splits"].add(_split_name(case))
    rows = []
    overlap_errors = []
    for campaign_id, info in sorted(campaigns.items()):
        splits = sorted(info["splits"])
        if len(splits) > 1:
            overlap_errors.append(f"{campaign_id}: related cases are split across {splits}")
        rows.append({
            "campaign_id": campaign_id,
            "case_ids": info["case_ids"],
            "splits": splits,
            "kept_together": len(splits) <= 1,
        })
    if overlap_errors:
        raise ValueError("; ".join(overlap_errors))
    return {
        "campaign_count": len(rows),
        "development_campaigns": [row["campaign_id"] for row in rows if row["splits"] == ["development"]],
        "holdout_campaigns": [row["campaign_id"] for row in rows if row["splits"] == ["holdout"]],
        "campaigns": rows,
        "overlap_errors": overlap_errors,
    }


def _edge_key(edge) -> str:
    if isinstance(edge, dict):
        return f"{edge['source']}|{edge['target']}|{edge['relation']}"
    return f"{edge[0]}|{edge[1]}|{edge[2]}"


def _prf(predicted: set[str], gold: set[str]) -> dict:
    true_pos = len(predicted & gold)
    precision = true_pos / len(predicted) if predicted else (1.0 if not gold else 0.0)
    recall = true_pos / len(gold) if gold else (1.0 if not predicted else 0.0)
    f1 = 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)
    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "true_positive": true_pos,
        "predicted": len(predicted),
        "gold": len(gold),
    }


def _mean(rows: list[dict], key: str) -> float:
    return round(sum(row[key] for row in rows) / len(rows), 4) if rows else 0.0


def audit_v1_false_positives(cases: list[dict]) -> dict:
    """Reproduce the original visualization-subgraph false-positive pattern."""
    fp_by_relation = Counter()
    fp_by_kind = Counter()
    fp_edges = Counter()
    per_case = []
    for case in cases:
        redaction = redact_text(case["text"])
        evidence = findings(redaction.redacted_text)
        predicted_signals = set(extract_signals(
            redaction.redacted_text,
            rule_codes=[entry["code"] for entry in evidence],
            forensic_tags=redaction.forensic_tags,
            total_masked=redaction.total_masked,
        ))
        context = retrieve_graph_context(sorted(predicted_signals))
        predicted = {
            (edge["source"], edge["target"], edge["relation"])
            for edge in context["subgraph"]["edges"]
        }
        gold = {tuple(edge) for edge in case["gold_edges"]}
        false_pos = predicted - gold
        scores = _prf({_edge_key(edge) for edge in predicted}, {_edge_key(edge) for edge in gold})
        per_case.append({
            "id": case["id"],
            "predicted": scores["predicted"],
            "gold": scores["gold"],
            "false_positives": len(false_pos),
            "precision": round(scores["precision"], 4),
            "recall": round(scores["recall"], 4),
        })
        for source, target, relation in false_pos:
            fp_edges[(source, target, relation)] += 1
            fp_by_relation[relation] += 1
            if source.startswith("sig:"):
                fp_by_kind["signal_to_typology"] += 1
            elif source.startswith("typ:"):
                fp_by_kind["typology_visualization_edge"] += 1
            else:
                fp_by_kind["other"] += 1
    return {
        "cause": (
            "V1 scored the visualization subgraph, which dumps reachable CITES, "
            "MITIGATED_BY, REPORTED_TO and ESCALATES_TO edges, against a sparse reviewed gold set."
        ),
        "false_positive_count": int(sum(fp_edges.values())),
        "unique_false_positive_edges": len(fp_edges),
        "by_relation": dict(fp_by_relation),
        "by_kind": dict(fp_by_kind),
        "top_false_positive_edges": [
            {"edge": f"{src}|{dst}|{rel}", "count": count}
            for (src, dst, rel), count in fp_edges.most_common(15)
        ],
        "per_case": per_case,
    }


def _score_cases(cases: list[dict], min_confidence: float, policy: dict) -> dict:
    edge_rows = []
    type_rows = defaultdict(list)
    false_positives = Counter()
    retrieval = {mode: {"recall": [], "mrr": [], "latency_ms": []} for mode in ("hybrid", "graph_only", "hybrid_graph")}

    for case in cases:
        predicted = predict_case_edges(
            case["text"],
            min_confidence=min_confidence,
            anchor_only=policy["anchor_only"],
            cites_policy=policy["cites_policy"],
        )
        pred_keys = {_edge_key(edge) for edge in predicted["documented_edges"]}
        gold_keys = {_edge_key(edge) for edge in case["gold_edges"]}
        edge_rows.append(_prf(pred_keys, gold_keys))
        for key in pred_keys - gold_keys:
            false_positives[key] += 1
        by_type_pred = defaultdict(set)
        by_type_gold = defaultdict(set)
        for key in pred_keys:
            by_type_pred[key.split("|")[2]].add(key)
        for key in gold_keys:
            by_type_gold[key.split("|")[2]].add(key)
        for relation in set(by_type_pred) | set(by_type_gold):
            type_rows[relation].append(_prf(by_type_pred[relation], by_type_gold[relation]))

        gold_sources = set(case["gold_sources"])
        query = predicted["extraction"]["redacted_text"]
        started = perf_counter()
        hybrid = synthesize_cited_guidance(query, top_k=5, mode="hybrid")
        retrieval["hybrid"]["latency_ms"].append((perf_counter() - started) * 1000.0)
        graph_sources = []
        for edge in predicted["edges"]:
            if edge["target"].startswith("src:"):
                doc_id = edge["target"][4:]
                if doc_id not in graph_sources:
                    graph_sources.append(doc_id)
        started = perf_counter()
        hybrid_graph = synthesize_cited_guidance(
            query,
            signals=predicted["extraction"]["signals"],
            graph_boosts={doc_id: 1.0 for doc_id in graph_sources},
            top_k=5,
            mode="hybrid_graph",
        )
        retrieval["hybrid_graph"]["latency_ms"].append((perf_counter() - started) * 1000.0)
        started = perf_counter()
        _ = [edge["target"][4:] for edge in predicted["edges"] if edge["target"].startswith("src:")]
        retrieval["graph_only"]["latency_ms"].append((perf_counter() - started) * 1000.0)

        mode_ids = {
            "hybrid": [source["doc_id"] for source in hybrid["sources"]],
            "graph_only": graph_sources[:5],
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

    retrieval_summary = {}
    for mode, values in retrieval.items():
        ordered = sorted(values["latency_ms"]) or [0.0]
        p95_idx = min(len(ordered) - 1, max(0, math.ceil(0.95 * len(ordered)) - 1))
        retrieval_summary[mode] = {
            "recall_at_5": round(sum(values["recall"]) / len(values["recall"]), 4) if values["recall"] else 0.0,
            "mrr": round(sum(values["mrr"]) / len(values["mrr"]), 4) if values["mrr"] else 0.0,
            "p50_latency_ms": round(median(ordered), 2),
            "p95_latency_ms": round(ordered[p95_idx], 2),
        }

    return {
        "case_count": len(cases),
        "edge_precision": _mean(edge_rows, "precision"),
        "edge_recall": _mean(edge_rows, "recall"),
        "edge_f1": _mean(edge_rows, "f1"),
        "relationship_types": {
            relation: {
                "precision": _mean(rows, "precision"),
                "recall": _mean(rows, "recall"),
                "f1": _mean(rows, "f1"),
            }
            for relation, rows in sorted(type_rows.items())
        },
        "false_positive_edges": [
            {"edge": edge, "count": count}
            for edge, count in false_positives.most_common(15)
        ],
        "retrieval_comparison": retrieval_summary,
    }


def evaluate_graph_v2() -> dict:
    cases = json.loads(CASE_PATH.read_text(encoding="utf-8"))
    campaign_split = _campaign_split_report(cases)
    development = [case for case in cases if _split_name(case) == "development"]
    holdout = [case for case in cases if _split_name(case) == "holdout"]
    if not development or not holdout:
        raise ValueError("campaign-separated GraphRAG evaluation needs both development and holdout cases")

    development_grid = []
    best = None
    for policy in POLICIES:
        for threshold in THRESHOLDS:
            scored = _score_cases(development, threshold, policy)
            row = {
                "min_confidence": threshold,
                "anchor_only": policy["anchor_only"],
                "cites_policy": policy["cites_policy"],
                "edge_precision": scored["edge_precision"],
                "edge_recall": scored["edge_recall"],
                "edge_f1": scored["edge_f1"],
            }
            development_grid.append(row)
            rank = (row["edge_f1"], row["edge_precision"], row["edge_recall"])
            if best is None or rank > (best["edge_f1"], best["edge_precision"], best["edge_recall"]):
                best = row

    chosen_policy = {
        "anchor_only": best["anchor_only"],
        "cites_policy": best["cites_policy"],
    }
    chosen = best["min_confidence"]
    development_scores = _score_cases(development, chosen, chosen_policy)
    holdout_scores = _score_cases(holdout, chosen, chosen_policy)
    graph = build_knowledge_graph()
    v1_audit = audit_v1_false_positives(cases)
    report = {
        "benchmark": "graphrag_v2",
        "live_checker_unchanged": True,
        "gold_definition": "reviewed_case_gold_edges",
        "gold_source": "reviewed gold_edges in recruitshield/knowledge/graph_eval.json",
        "v1_edge_precision_note": (
            "V1 scored visualization-subgraph edges against the sparse reviewed gold set "
            "and measured edge precision 0.147. V2 predicts only case-supported documented edges "
            "and scores them against the same reviewed gold_edges."
        ),
        "v1_false_positive_audit": v1_audit,
        "methodology": [
            "V1 false-positive edges were audited on the same 18 reviewed cases.",
            "Predicted edges must be documented graph relationships supported by extracted signals.",
            "Each predicted edge records relationship type, evidence source, supporting text and confidence.",
            "A typology is kept only when an anchoring signal relationship is present.",
            "Citation edges are emitted only under the development-selected citation policy.",
            "Action, authority and escalation schema neighbours are treated as inferred and are not scored as predicted case edges.",
            "Documented investigation edges are scored separately from inferred identifier clues.",
            "Shared phone, UPI or email identifiers do not create SAME_AS or AFFILIATED_WITH edges.",
            "Campaign IDs are grouping keys only. Related GraphRAG cases stay in one split.",
            "Original holdout cases remain holdout. Development siblings of a holdout campaign move to holdout so the campaign is not split.",
            "The confidence threshold and citation policy are selected on the campaign-separated development cases only.",
            "Holdout campaigns are scored once after selection against the original reviewed gold_edges.",
        ],
        "relationship_catalog": {
            "documented": [
                "INDICATES", "PAYMENT_RAIL", "CHANNELS", "LURES_WITH", "MONETIZES",
                "EXPLOITS", "OBFUSCATES", "PRESSURE_TACTIC", "CITES",
            ],
            "inferred_clues": ["CONTACT_CASE_ASSOCIATION"],
            "forbidden_without_independent_evidence": ["SAME_AS", "AFFILIATED_WITH", "SAME_ENTITY"],
            "note": (
                "This research graph is a signal-typology-advisory graph. Employer-recruiter "
                "affiliation and vacancy-employer association are not inferred from shared identifiers."
            ),
        },
        "split": {
            "method": "campaign-separated",
            "development": [case["id"] for case in development],
            "holdout": [case["id"] for case in holdout],
            "development_campaigns": campaign_split["development_campaigns"],
            "holdout_campaigns": campaign_split["holdout_campaigns"],
            "campaign_count": campaign_split["campaign_count"],
            "campaigns": campaign_split["campaigns"],
            "note": (
                "Related GraphRAG cases share a campaign_id grouping key and stay in one split. "
                "This is a campaign-separated research holdout on reviewed graph cases. "
                "It is not the 14-case real-world reviewer sample and not independent real-world adjudication."
            ),
        },
        "acceptance_target": {
            "holdout_edge_precision_min": 0.5,
            "holdout_edge_recall_min": 0.45,
            "note": "Project acceptance target, not an industry benchmark.",
        },
        "graph_nodes": graph.number_of_nodes(),
        "graph_edges": graph.number_of_edges(),
        "development_threshold_search": development_grid,
        "selected_min_confidence": chosen,
        "selected_policy": chosen_policy,
        "development": development_scores,
        "holdout": holdout_scores,
        "holdout_meets_acceptance_target": (
            holdout_scores["edge_precision"] >= 0.50 and holdout_scores["edge_recall"] >= 0.45
        ),
        "limitations": [
            "This remains a signal-typology-advisory graph, not a live employer identity graph.",
            "Reviewed gold edges are sparse. Extra schema-valid actions are not treated as reviewed case relationships.",
            "Holdout cases are campaign-separated research cases, not independent real-world adjudication.",
            "GraphRAG campaign IDs group related research scenarios. They are not the real-world reviewer campaign IDs.",
            "Detector V1 was not changed.",
        ],
    }
    RESULTS.mkdir(exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(evaluate_graph_v2(), indent=2))
