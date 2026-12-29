"""Compare Detector V1 and V2 without using the holdout as a tuning set."""

from __future__ import annotations

import json
from pathlib import Path

from .corpus import load_corpus
from .detector import inspect

RESULTS = Path(__file__).resolve().parents[1] / "results" / "detector_v2_regression.json"


def _split_name(case: dict) -> str:
    return str(case.get("split") or case.get("proposed_split") or "development")


def compare_versions(cases: list[dict] | None = None) -> dict:
    rows = cases if cases is not None else load_corpus()
    development = [case for case in rows if _split_name(case) != "holdout"]
    holdout = [case for case in rows if _split_name(case) == "holdout"]

    def score(subset: list[dict]) -> dict:
        disagreements = []
        unsafe = 0
        for case in subset:
            text = case.get("text") or case.get("redacted_text") or ""
            v1 = inspect(text, rules_only=True, version="v1")
            v2 = inspect(text, rules_only=True, version="v2")
            if v1["risk"] != v2["risk"] or v1["investigation"]["outcome"] != v2["investigation"]["outcome"]:
                disagreements.append(case.get("case_id") or case.get("id"))
            if v2["risk"] not in ("High Risk", "Insufficient Evidence"):
                unsafe += 1
            if "safe" in str(v2.get("status_label", "")).lower():
                unsafe += 1
        return {
            "size": len(subset),
            "v1_v2_disagreements": disagreements,
            "agreement": not disagreements,
            "unsafe_v2_outcomes": unsafe,
        }

    report = {
        "detector_v1": "historical_baseline",
        "detector_v2": "development",
        "holdout_used_for_tuning": False,
        "development": score(development),
        "holdout": score(holdout),
        "note": (
            "V2 currently preserves V1 classification decisions. "
            "The 200-case holdout is reported separately and is not a tuning dataset. "
            "Synthetic agreement is not real-world performance."
        ),
    }
    return report


def write_report(report: dict, path: Path | None = None) -> Path:
    target = path or RESULTS
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return target


def main() -> None:
    report = compare_versions()
    write_report(report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
