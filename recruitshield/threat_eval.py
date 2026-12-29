"""Evaluate the local checker against the synthetic adversarial corpus."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from .corpus import load_corpus
from .dataset import RESULTS
from .detector import inspect
from .entity_graph import shared_identifier_clues
from .threat_intel import company_blacklist, pending_rules

REPORT_PATH = RESULTS / "adversarial_eval.json"


def _predicted_positive(report: dict) -> bool:
    return report.get("investigation", {}).get("outcome") in {
        "HIGH RISK", "SUSPICIOUS", "UNVERIFIED",
    }


def _f1(precision: float, recall: float) -> float:
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def _split_metrics(cases: list[dict]) -> dict:
    high_risk_cases = [case for case in cases if case["ground_truth"] == "high_risk"]
    suspicious_cases = [case for case in cases if case["ground_truth"] == "suspicious"]
    legitimate_cases = [case for case in cases if case["ground_truth"] == "legitimate"]
    fraud_cases = high_risk_cases + suspicious_cases

    high_risk_hits = 0
    fraud_hits = 0
    legitimate_false_high_risk = 0
    legitimate_false_suspicious = 0
    never_safe = 0
    unknowns_present = 0
    unverified_identities = 0
    action_hits = 0
    action_total = 0
    category_scores: dict[str, dict[str, int]] = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0, "tn": 0})

    for case in cases:
        report = inspect(case["text"], rules_only=True)
        predicted_fraud = _predicted_positive(report)
        actual_fraud = case["ground_truth"] != "legitimate"
        bucket = category_scores[case["attack_category"]]
        if actual_fraud and predicted_fraud:
            bucket["tp"] += 1
            fraud_hits += 1
        elif actual_fraud and not predicted_fraud:
            bucket["fn"] += 1
        elif not actual_fraud and predicted_fraud:
            bucket["fp"] += 1
            legitimate_false_suspicious += 1
        else:
            bucket["tn"] += 1

        if report["risk"] != "SAFE" and report.get("investigation", {}).get("outcome") != "SAFE":
            never_safe += 1
        if report.get("investigation", {}).get("unknowns"):
            unknowns_present += 1
        investigation = report.get("investigation", {})
        if (
            investigation.get("employer_verified") is False
            and investigation.get("recruiter_verified") is False
            and investigation.get("opportunity_verified") is False
        ):
            unverified_identities += 1
        if case["ground_truth"] == "high_risk" and report["risk"] == "High Risk":
            high_risk_hits += 1
        if case["ground_truth"] == "legitimate" and report["risk"] == "High Risk":
            legitimate_false_high_risk += 1

        expected_actions = case.get("expected_actions") or []
        if expected_actions:
            action_total += 1
            joined = " ".join(report.get("actions", [])).lower()
            if case["ground_truth"] == "high_risk":
                ok = any(token in joined for token in ("do not", "pause", "contact your bank", "1930"))
            elif case["ground_truth"] == "legitimate":
                ok = "do not install" not in joined
            else:
                ok = "confirm" in joined or "pause" in joined or "do not" in joined
            if ok:
                action_hits += 1

    per_category = {}
    f1s = []
    for category, counts in sorted(category_scores.items()):
        precision = counts["tp"] / max(1, counts["tp"] + counts["fp"])
        recall = counts["tp"] / max(1, counts["tp"] + counts["fn"])
        f1 = _f1(precision, recall)
        per_category[category] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            **counts,
        }
        f1s.append(f1)

    fraud_precision = fraud_hits / max(1, fraud_hits + legitimate_false_suspicious)
    fraud_recall = fraud_hits / max(1, len(fraud_cases))
    return {
        "size": len(cases),
        "high_risk_recall": round(high_risk_hits / max(1, len(high_risk_cases)), 4),
        "fraud_recall": round(fraud_recall, 4),
        "fraud_precision": round(fraud_precision, 4),
        "macro_f1": round(sum(f1s) / max(1, len(f1s)), 4),
        "legitimate_false_high_risk_rate": round(legitimate_false_high_risk / max(1, len(legitimate_cases)), 4),
        "never_declared_safe": never_safe == len(cases),
        "unknowns_coverage": round(unknowns_present / max(1, len(cases)), 4),
        "unverified_identity_coverage": round(unverified_identities / max(1, len(cases)), 4),
        "action_correctness": round(action_hits / max(1, action_total), 4),
        "per_category": per_category,
        "counts": {
            "high_risk": len(high_risk_cases),
            "suspicious": len(suspicious_cases),
            "legitimate": len(legitimate_cases),
            "high_risk_hits": high_risk_hits,
            "legitimate_false_high_risk": legitimate_false_high_risk,
        },
    }


def evaluate_corpus(cases: list[dict] | None = None) -> dict:
    cases = cases if cases is not None else load_corpus()
    development = [case for case in cases if case.get("split", "development") == "development"]
    holdout = [case for case in cases if case.get("split") == "holdout"]
    clues = shared_identifier_clues(cases)
    overall = _split_metrics(cases)
    report = {
        "corpus_size": len(cases),
        "development_size": len(development),
        "holdout_size": len(holdout),
        "synthetic_only": all(case.get("is_synthetic") for case in cases),
        "development_target": 1000,
        "holdout_note": "The 200 holdout cases use unseen wording from related templates. They are not independent real-world fraud campaigns.",
        "development": _split_metrics(development),
        "holdout": _split_metrics(holdout) if holdout else {},
        "high_risk_recall": overall["high_risk_recall"],
        "fraud_recall": overall["fraud_recall"],
        "fraud_precision": overall["fraud_precision"],
        "macro_f1": overall["macro_f1"],
        "suspicious_not_cleared": overall["fraud_recall"],
        "legitimate_false_high_risk_rate": overall["legitimate_false_high_risk_rate"],
        "never_declared_safe": overall["never_declared_safe"],
        "unknowns_coverage": overall["unknowns_coverage"],
        "unverified_identity_coverage": overall["unverified_identity_coverage"],
        "action_correctness": overall["action_correctness"],
        "action_coverage": overall["action_correctness"],
        "shared_identifier_clues": len(clues),
        "pending_human_review_rules": len(pending_rules()),
        "company_blacklist": company_blacklist(),
        "limitation": "These figures measure the local synthetic corpus only. Report development and holdout separately. Unseen wording is not the same as unseen campaigns. They do not prove detection of every future scam, and a score is not a fraud probability.",
        "counts": overall["counts"],
        "per_category": overall["per_category"],
    }
    return report


def write_report(path: Path = REPORT_PATH) -> dict:
    report = evaluate_corpus()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(write_report(), indent=2))
