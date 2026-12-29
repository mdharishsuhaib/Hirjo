"""Check that related real-world campaigns stay together before evaluation."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from .evidence_collection import load_inbox

RESULTS_PATH = Path(__file__).resolve().parents[1] / "results" / "campaign_overlap.json"


def campaign_overlap_report(inbox: dict | None = None) -> dict:
    data = inbox if inbox is not None else load_inbox()
    campaigns = defaultdict(lambda: {"case_ids": [], "splits": set(), "sources": set()})
    for case in data.get("cases") or []:
        campaign_id = case.get("campaign_id") or "missing-campaign"
        campaigns[campaign_id]["case_ids"].append(case.get("case_id"))
        if case.get("proposed_split") or case.get("split"):
            campaigns[campaign_id]["splits"].add(case.get("proposed_split") or case.get("split"))
        if case.get("source_url"):
            campaigns[campaign_id]["sources"].add(case["source_url"])

    rows = []
    overlap_errors = []
    for campaign_id, info in sorted(campaigns.items()):
        splits = sorted(info["splits"])
        if len(splits) > 1:
            overlap_errors.append(f"{campaign_id}: related cases are split across {splits}")
        rows.append({
            "campaign_id": campaign_id,
            "case_count": len(info["case_ids"]),
            "case_ids": info["case_ids"],
            "splits": splits,
            "source_count": len(info["sources"]),
            "kept_together": len(splits) <= 1,
        })
    return {
        "campaign_count": len(rows),
        "case_count": sum(row["case_count"] for row in rows),
        "overlap_errors": overlap_errors,
        "ready_for_split_assignment": not overlap_errors,
        "campaigns": rows,
        "note": (
            "Related cases that share a campaign_id must stay in one evaluation split. "
            "This check does not score Hirjo and does not create reviewer labels."
        ),
    }


def write_report(report: dict, path: Path | None = None) -> Path:
    target = path or RESULTS_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return target


def main() -> None:
    report = campaign_overlap_report()
    write_report(report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
