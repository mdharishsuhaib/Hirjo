import unittest

from recruitshield.graph import build_knowledge_graph, extract_signals, retrieve_graph_context
from recruitshield.rag import synthesize_cited_guidance


class RagAndGraphTests(unittest.TestCase):
    def test_knowledge_graph_structure_and_multihop_retrieval(self):
        graph = build_knowledge_graph()
        self.assertGreaterEqual(graph.number_of_nodes(), 30)
        self.assertGreaterEqual(graph.number_of_edges(), 40)

        signals = extract_signals(
            "Pay onboarding fee urgently via WhatsApp [URL] and share OTP [SECRET].",
            rule_codes=["fee_request", "secret_request"],
            forensic_tags=["off_platform_messaging_link", "upi_handle_present"],
            total_masked=2,
        )
        ctx = retrieve_graph_context(signals)
        typology_ids = [t["id"] for t in ctx["matched_typologies"]]
        self.assertIn("typ:advance_fee", typology_ids)
        self.assertIn("typ:credential_harvesting", typology_ids)
        self.assertTrue(ctx["reasoning_paths"])
        self.assertTrue(ctx["doc_boosts"])
        self.assertTrue(ctx["subgraph"]["nodes"])
        self.assertTrue(ctx["subgraph"]["edges"])

    def test_rag_citations_are_grounded_and_verified(self):
        rag = synthesize_cited_guidance(
            "Recruiter demanded UPI PIN and refundable onboarding fee on Telegram",
            signals=["fee_request", "secret_request", "upi_handle_present"],
            top_k=4,
            mode="hybrid_graph",
        )
        self.assertEqual(len(rag["sources"]), 4)
        self.assertEqual(rag["verification"]["citation_precision"], 1.0)
        self.assertEqual(rag["verification"]["citation_coverage"], 1.0)
        valid_ids = {s["citation_id"] for s in rag["sources"]}
        for claim in rag["grounded_guidance"]:
            self.assertTrue(set(claim["citations"]).issubset(valid_ids))


if __name__ == "__main__":
    unittest.main()
