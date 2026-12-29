import unittest

from recruitshield.benchmark import evaluate_rag_and_graph_ablation


class BenchmarkTests(unittest.TestCase):
    def test_ablation_metrics_and_hybrid_graph_gain(self):
        result = evaluate_rag_and_graph_ablation()
        ablation = result["retrieval_ablation"]
        self.assertEqual(set(ablation), {"sparse", "dense", "hybrid", "hybrid_graph"})
        for mode, metrics in ablation.items():
            self.assertGreaterEqual(metrics["recall_at_3"], 0.0, msg=mode)
            self.assertLessEqual(metrics["recall_at_3"], 1.0, msg=mode)
            self.assertEqual(metrics["citation_precision"], 1.0, msg=mode)
            self.assertGreater(metrics["p50_latency_ms"], 0.0, msg=mode)
        self.assertGreaterEqual(
            ablation["hybrid_graph"]["recall_at_3"],
            ablation["sparse"]["recall_at_3"],
        )
        self.assertGreater(ablation["hybrid_graph"]["typology_recall"], 0.7)


if __name__ == "__main__":
    unittest.main()
