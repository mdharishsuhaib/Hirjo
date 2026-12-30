"""Record two-person evidence labels. Reviewers do not see Hirjo output."""

from __future__ import annotations

import argparse
import json

from .evidence_collection import (
    inbox_status,
    load_batch2,
    load_inbox,
    promote_reviewed_cases,
    public_case,
    record_adjudication,
    record_review,
    review_queue_cases,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="list collected cases without Hirjo scores")
    parser.add_argument("--reviewer", help="reviewer identifier")
    parser.add_argument("--case", help="case identifier")
    parser.add_argument("--label", help="high_risk, suspicious, legitimate, or unresolved")
    parser.add_argument("--reasoning", help="reviewer reasoning")
    parser.add_argument("--evidence", help="supporting evidence from the public source")
    parser.add_argument("--adjudicate", action="store_true", help="record an independent adjudication")
    parser.add_argument("--promote", action="store_true", help="move twice-reviewed cases into the scored corpus")
    args = parser.parse_args()

    if args.list:
        inbox = load_inbox()
        batch = inbox_status(load_batch2())
        status = inbox_status(inbox)
        status["pending_batch_count"] = batch["collected_count"]
        status["pending_batch_review_count"] = batch["pending_review_count"]
        payload = {
            "status": status,
            "cases": [public_case(case, args.reviewer) for case in review_queue_cases()],
        }
        print(json.dumps(payload, indent=2))
        return
    if args.promote:
        corpus = promote_reviewed_cases()
        print(json.dumps({"promoted_count": len(corpus["cases"]), "status": corpus["status"]}, indent=2))
        return
    if args.adjudicate:
        if not (args.reviewer and args.case and args.label and args.reasoning):
            parser.error("adjudication needs --reviewer, --case, --label and --reasoning")
        print(json.dumps(record_adjudication(args.case, args.reviewer, args.label, args.reasoning), indent=2))
        return
    if not (args.reviewer and args.case and args.label and args.reasoning and args.evidence):
        parser.error("use --list, --promote, --adjudicate, or --reviewer/--case/--label/--reasoning/--evidence")
    print(json.dumps(
        record_review(args.case, args.reviewer, args.label, args.reasoning, args.evidence),
        indent=2,
    ))


if __name__ == "__main__":
    main()
