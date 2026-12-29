"""Optional offline integration checks for a completed local benchmark."""

import json
import os
import unittest

import joblib

from recruitshield.dataset import ARTIFACTS, RESULTS, prepare
from recruitshield.train import ARMS, metrics


@unittest.skipUnless(os.environ.get("CHECK_MODELS") == "1", "requires locally trained artifacts")
class ArtifactTests(unittest.TestCase):
    def test_saved_models_reproduce_validation_ranking(self):
        validation = prepare()["validation"]
        dataset = json.loads((RESULTS / "dataset.json").read_text())
        texts = [row.text for row in validation]
        labels = [row.label for row in validation]
        for name in ARMS:
            folder = ARTIFACTS / name
            if not (folder / "metrics.json").exists():
                continue
            with self.subTest(model=name):
                report = json.loads((folder / "metrics.json").read_text())
                self.assertEqual(report, json.loads((RESULTS / f"{name}.json").read_text()))
                self.assertEqual(report["split_sha256"], dataset["split_sha256"])
                if name == "bert":
                    from recruitshield import bert
                    scores = bert.predict(bert.load(folder), texts)
                elif name == "bert_tuned":
                    from recruitshield import bert
                    scores = bert.predict_tuned(bert.load(folder), texts)
                else:
                    model = joblib.load(folder / "pipeline.joblib")
                    scores = model.predict_proba(texts)[:, 1]
                actual = metrics(labels, scores, report["threshold"])
                for metric, value in actual.items():
                    self.assertAlmostEqual(value, report["validation"][metric], places=6, msg=metric)
