import json
import unittest
from pathlib import Path

from recruitshield.graph_eval_v2 import evaluate_graph_v2
from recruitshield.graph_relations import predict_case_edges
from recruitshield.rag_cost import measure_costs

ROOT = Path(__file__).resolve().parents[1]


class GraphV2Tests(unittest.TestCase):
    def test_shared_identifier_does_not_create_affiliation(self):
        predicted = predict_case_edges("Call me at 9000012345 about the role.")
        relations = {edge["relation"] for edge in predicted["edges"]}
        self.assertTrue(relations.isdisjoint({"SAME_AS", "AFFILIATED_WITH", "SAME_ENTITY"}))
        for edge in predicted["edges"]:
            self.assertTrue(edge["documented"])
            self.assertIn("supporting_text", edge)
            self.assertIn("confidence", edge)

    def test_holdout_edge_quality_meets_project_target(self):
        report = evaluate_graph_v2()
        holdout = report["holdout"]
        self.assertEqual(report["gold_definition"], "reviewed_case_gold_edges")
        self.assertGreaterEqual(holdout["edge_precision"], 0.50)
        self.assertGreaterEqual(holdout["edge_recall"], 0.45)
        self.assertTrue(report["holdout_meets_acceptance_target"])
        self.assertTrue(report["live_checker_unchanged"])
        self.assertEqual(report["gold_definition"], "reviewed_case_gold_edges")
        self.assertGreater(report["v1_false_positive_audit"]["false_positive_count"], 0)
        self.assertIn("CONTACT_CASE_ASSOCIATION", report["relationship_catalog"]["inferred_clues"])

    def test_graph_holdout_is_campaign_separated(self):
        report = evaluate_graph_v2()
        split = report["split"]
        self.assertEqual(split["method"], "campaign-separated")
        self.assertTrue(split["campaigns"])
        self.assertTrue(all(row["kept_together"] for row in split["campaigns"]))
        development = set(split["development"])
        holdout = set(split["holdout"])
        self.assertTrue(development)
        self.assertTrue(holdout)
        self.assertTrue(development.isdisjoint(holdout))
        for row in split["campaigns"]:
            case_ids = set(row["case_ids"])
            self.assertTrue(case_ids <= development or case_ids <= holdout)
        cases = json.loads((ROOT / "recruitshield/knowledge/graph_eval.json").read_text(encoding="utf-8"))
        self.assertEqual(len(cases), 18)
        self.assertTrue(all(case.get("campaign_id") and case.get("split") for case in cases))


class CostBenchmarkTests(unittest.TestCase):
    def test_cost_report_separates_api_cost_from_compute(self):
        report = measure_costs(include_generation=False)
        self.assertEqual(report["paid_api_cost_usd"], 0.0)
        self.assertIn("estimated_kwh", report["extractive_rag"]["energy"])
        self.assertGreater(report["extractive_rag"]["cpu_seconds"], 0.0)
        self.assertGreater(report["extractive_rag"]["peak_rss_mib"], 0.0)
        self.assertIn("available", report["gpu"])
        self.assertIn("not a claim that compute is free", report["billed_infrastructure_note"])
        self.assertIn("estimated_local_compute", report)
        saved = json.loads((ROOT / "results/rag_cost_benchmark.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["paid_api_cost_usd"], 0.0)


if __name__ == "__main__":
    unittest.main()
