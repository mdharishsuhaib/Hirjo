import json
import unittest
from pathlib import Path

from recruitshield.graph_eval import evaluate_graph
from recruitshield.rag import load_corpus
from recruitshield.rag_eval import evaluate_rag_v2

ROOT = Path(__file__).resolve().parents[1]


class ResearchPortfolioTests(unittest.TestCase):
    def test_rag_v2_has_fifty_reviewed_questions(self):
        queries = json.loads((ROOT / "recruitshield/knowledge/rag_eval_v2.json").read_text(encoding="utf-8"))
        known = {chunk.doc_id for chunk in load_corpus()}
        self.assertEqual(len(queries), 50)
        self.assertEqual(len({item["id"] for item in queries}), 50)
        for item in queries:
            self.assertTrue(item["gold_sources"])
            self.assertTrue(set(item["gold_sources"]).issubset(known), msg=item["id"])
            self.assertTrue(item["required_facts"])
            self.assertTrue(item["reference_answer"])

    def test_rag_v2_reports_accuracy_latency_and_zero_api_cost(self):
        report = evaluate_rag_v2()
        self.assertEqual(report["query_count"], 50)
        hybrid = report["retrieval_ablation"]["hybrid_graph"]
        self.assertGreaterEqual(hybrid["recall_at_5"], 0.0)
        self.assertLessEqual(hybrid["extractive_answer_accuracy"], 1.0)
        self.assertGreater(hybrid["p50_latency_ms"], 0.0)
        self.assertEqual(hybrid["external_api_cost_usd"], 0.0)
        self.assertIn("not neural embedding", report["dense_retrieval_note"])

    def test_graph_evaluation_reports_entities_edges_and_retrieval(self):
        report = evaluate_graph()
        self.assertEqual(report["case_count"], 18)
        self.assertGreaterEqual(report["entity_signals"]["recall"], 0.0)
        self.assertIn("hybrid", report["retrieval_comparison"])
        self.assertIn("graph_only", report["retrieval_comparison"])
        self.assertIn("hybrid_graph", report["retrieval_comparison"])
        self.assertIn("clues, not proof", report["relationships"]["note"])


class InferenceArtifactTests(unittest.TestCase):
    def test_saved_bert_tuned_can_score_text(self):
        weights = ROOT / "artifacts/bert_tuned/model.safetensors"
        if not weights.exists():
            self.skipTest("saved BERT artifacts are not present")
        from recruitshield.inference import predict_texts

        rows = predict_texts(["Pay a refundable onboarding fee today."], arm="bert_tuned")
        self.assertEqual(rows[0]["arm"], "bert_tuned")
        self.assertGreaterEqual(rows[0]["uncalibrated_score"], 0.0)
        self.assertLessEqual(rows[0]["uncalibrated_score"], 1.0)
        self.assertIn("not a fraud probability", rows[0]["note"])


if __name__ == "__main__":
    unittest.main()
