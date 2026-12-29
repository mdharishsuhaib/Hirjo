import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from recruitshield.corpus import ADV_TEXTS, CATEGORIES, LEGITIMATE_TEXTS, build_corpus, write_corpus
from recruitshield.detector import inspect
from recruitshield.entity_graph import clues_in_text, shared_identifier_clues
from recruitshield.threat_eval import evaluate_corpus
from recruitshield.threat_intel import active_detection_rules, company_blacklist, pending_rules
from recruitshield.threats import load_catalogue


CATALOGUE = load_catalogue()
SCENARIO_TEXT = {item["id"]: item["test_text"] for item in CATALOGUE["scenarios"]}


class ThreatCatalogueTests(unittest.TestCase):
    def test_catalogue_covers_scenarios_adversarial_and_legitimate_cases(self):
        self.assertEqual(len(CATALOGUE["scenarios"]), 22)
        self.assertEqual(len(CATALOGUE["adversarial_cases"]), 15)
        self.assertEqual(len(CATALOGUE["legitimate_cases"]), 7)
        self.assertIn("synthetic", CATALOGUE["synthetic_notice"].lower())
        self.assertEqual(CATALOGUE["corpus_target"]["development_target"], 1000)

    def test_sophisticated_messages_are_not_cleared_as_safe(self):
        for scenario in CATALOGUE["scenarios"]:
            with self.subTest(scenario=scenario["id"]):
                report = inspect(scenario["test_text"], rules_only=True)
                self.assertNotEqual(report["risk"], "SAFE")
                self.assertNotIn(report["investigation"]["outcome"], {"SAFE", "FRAUD", "SOURCE MATCHED", "IMPERSONATION"})
                self.assertFalse(report["investigation"]["employer_verified"])
                self.assertFalse(report["investigation"]["recruiter_verified"])
                self.assertFalse(report["investigation"]["opportunity_verified"])
                self.assertTrue(report["investigation"]["unknowns"])
                self.assertIn("No employer, vacancy or sender was verified", report["limitation"])
                if scenario["expected_local_outcome"] == "HIGH RISK":
                    self.assertEqual(report["risk"], "High Risk")
                else:
                    self.assertEqual(report["risk"], "Insufficient Evidence")

    def test_genuine_looking_outreach_stays_unverified(self):
        report = inspect(SCENARIO_TEXT["S01"], rules_only=True)
        self.assertEqual(report["risk"], "Insufficient Evidence")
        self.assertIn(report["investigation"]["outcome"], {"UNVERIFIED", "SUSPICIOUS"})
        self.assertTrue(any(item["id"] == "S01" for item in report["investigation"]["matched_scenarios"]))

    def test_lookalike_domain_is_review_not_proof(self):
        report = inspect(SCENARIO_TEXT["S02"], rules_only=True)
        self.assertEqual(report["risk"], "Insufficient Evidence")
        codes = {item["code"] for item in report["review_signals"]}
        self.assertIn("lookalike_domain", codes)
        self.assertNotIn("northstar-careers.example", json.dumps(report))

    def test_hidden_certification_language_is_suspicious_without_an_explicit_fee(self):
        report = inspect(SCENARIO_TEXT["S06"], rules_only=True)
        self.assertEqual(report["risk"], "Insufficient Evidence")
        self.assertEqual(report["investigation"]["outcome"], "SUSPICIOUS")
        self.assertIn("hidden_fee_language", {item["code"] for item in report["review_signals"]})

    def test_high_risk_process_demands(self):
        cases = {
            "S11": "software_install",
            "S14": "equipment_check",
            "S15": "money_mule",
            "S19": "credential_theft",
        }
        for scenario_id, code in cases.items():
            with self.subTest(scenario=scenario_id):
                report = inspect(SCENARIO_TEXT[scenario_id], rules_only=True)
                self.assertEqual(report["risk"], "High Risk")
                self.assertIn(code, {item["code"] for item in report["evidence"]})

    def test_legitimate_recruitment_is_not_called_high_risk(self):
        for case_id, text in LEGITIMATE_TEXTS.items():
            with self.subTest(case=case_id):
                report = inspect(text, rules_only=True)
                self.assertEqual(report["risk"], "Insufficient Evidence")
                self.assertNotEqual(report["investigation"]["outcome"], "HIGH RISK")

    def test_adversarial_fee_and_tanglish_and_install_cases(self):
        for case_id in ("ADV-05", "ADV-07", "ADV-11", "ADV-12", "ADV-14"):
            with self.subTest(case=case_id):
                report = inspect(ADV_TEXTS[case_id], rules_only=True)
                self.assertEqual(report["risk"], "High Risk")

    def test_corpus_is_synthetic_and_covers_catalogue(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "corpus.json"
            cases = write_corpus(path)
            loaded = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(cases), 1000)
        self.assertEqual(len(loaded), 1000)
        self.assertTrue(all(case["is_synthetic"] for case in loaded))
        self.assertTrue(all("Synthetic" in case["synthetic_notice"] for case in loaded))
        counts = Counter(case["attack_category"] for case in loaded)
        self.assertEqual(set(counts), set(CATEGORIES))
        self.assertTrue(all(counts[category] == 100 for category in CATEGORIES))
        self.assertEqual(sum(1 for case in loaded if case["split"] == "holdout"), 200)
        ids = {case["scenario_id"] for case in loaded}
        for scenario in CATALOGUE["scenarios"]:
            self.assertIn(scenario["id"], ids)
        required = {
            "case_id", "artifact_type", "attack_category", "lifecycle_stage", "language",
            "is_synthetic", "ground_truth", "expected_evidence", "expected_actions",
            "severity", "source_references",
        }
        self.assertTrue(required.issubset(loaded[0]))

    def test_shared_upi_is_an_investigative_clue_not_proof(self):
        clues = shared_identifier_clues(build_corpus())
        upi_clues = [clue for clue in clues if clue["kind"] == "upi"]
        self.assertTrue(upi_clues)
        self.assertTrue(all(clue["confidence"] == "investigative_clue" for clue in upi_clues))
        self.assertTrue(any(len(clue["claimed_employers"]) >= 2 for clue in upi_clues))
        bundle = clues_in_text(ADV_TEXTS["ADV-09"])
        self.assertTrue(bundle)
        self.assertNotIn("coordinator@okaxis", json.dumps(bundle))

    def test_threat_intel_requires_human_review_and_does_not_blacklist(self):
        self.assertTrue(pending_rules())
        self.assertEqual(active_detection_rules(), [])
        self.assertEqual(company_blacklist(), [])

    def test_evaluation_harness_reports_recall_and_false_positives(self):
        report = evaluate_corpus(build_corpus())
        self.assertTrue(report["synthetic_only"])
        self.assertTrue(report["never_declared_safe"])
        self.assertEqual(report["unknowns_coverage"], 1.0)
        self.assertEqual(report["unverified_identity_coverage"], 1.0)
        self.assertGreaterEqual(report["high_risk_recall"], 0.8)
        self.assertEqual(report["legitimate_false_high_risk_rate"], 0.0)
        self.assertEqual(report["development_target"], 1000)
        self.assertEqual(report["corpus_size"], 1000)
        self.assertEqual(report["development_size"], 800)
        self.assertEqual(report["holdout_size"], 200)
        self.assertIn("not independent real-world fraud campaigns", report["holdout_note"])
        self.assertGreaterEqual(report["holdout"]["high_risk_recall"], 0.7)
        self.assertEqual(report["company_blacklist"], [])
        self.assertIn("macro_f1", report)
        self.assertIn("action_correctness", report)


if __name__ == "__main__":
    unittest.main()
