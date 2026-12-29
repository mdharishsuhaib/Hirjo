"""Fit one experimental arm and evaluate its frozen validation threshold."""

import argparse
import json
from time import perf_counter

import joblib
import numpy as np
import psutil
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score, confusion_matrix, f1_score, precision_recall_curve,
    precision_score, recall_score,
)
from sklearn.pipeline import make_pipeline

from .dataset import ARTIFACTS, RESULTS, SEED, prepare
from .fetch import MODEL, REVISION

ARMS = ("unigram", "bigram", "bert", "bert_tuned")


def choose_threshold(labels, scores) -> float:
    precision, recall, thresholds = precision_recall_curve(labels, scores)
    f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-15)
    return float(thresholds[np.flatnonzero(f1[:-1] == f1[:-1].max())[-1]])


def metrics(labels, scores, threshold):
    predicted = np.asarray(scores) >= threshold
    tn, fp, fn, tp = confusion_matrix(labels, predicted, labels=[0, 1]).ravel()
    return {
        "precision": float(precision_score(labels, predicted, zero_division=0)),
        "recall": float(recall_score(labels, predicted, zero_division=0)),
        "macro_f1": float(f1_score(labels, predicted, average="macro", zero_division=0)),
        "average_precision": float(average_precision_score(labels, scores)),
        "prevalence": float(np.mean(labels)),
        "review_fraction": float(predicted.mean()),
        "tp": int(tp), "fp": int(fp), "tn": int(tn), "fn": int(fn),
    }


def fit(arm, train, output, validation=None):
    if arm == "bert":
        from . import bert
        bundle = bert.fit(train, output)
        return lambda texts: bert.predict(bundle, texts)
    if arm == "bert_tuned":
        from . import bert
        bundle = bert.fit_tuned(train, validation or [], output)
        return lambda texts: bert.predict_tuned(bundle, texts)

    pipeline = make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2 if arm == "bigram" else 1), min_df=3,
                        max_features=30_000, sublinear_tf=True),
        LogisticRegression(class_weight="balanced", solver="liblinear", random_state=SEED),
    )
    pipeline.fit([a.text for a in train], [a.label for a in train])
    joblib.dump(pipeline, output / "pipeline.joblib")
    return lambda texts: pipeline.predict_proba(texts)[:, 1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=ARMS)
    arm = parser.parse_args().arm
    parts = prepare()
    split_id = json.loads((RESULTS / "dataset.json").read_text())["split_sha256"]
    output = ARTIFACTS / arm
    output.mkdir(exist_ok=True)
    # Never serve newly written weights with the previous run's threshold.
    metadata = output / "metrics.json"
    metadata.unlink(missing_ok=True)
    report = {"arm": arm, "split_sha256": split_id, "seed": SEED}
    if arm in ("bert", "bert_tuned"):
        report.update(checkpoint=MODEL, revision=REVISION)
    print(f"Training {arm}", flush=True)
    start = perf_counter()
    predict = fit(arm, parts["train"], output, validation=parts["validation"])
    report["fit_and_save_seconds"] = round(perf_counter() - start, 3)
    for name in ("validation", "test"):
        rows = parts[name]
        labels = [a.label for a in rows]
        start = perf_counter()
        scores = predict([a.text for a in rows])
        elapsed = perf_counter() - start
        if name == "validation":
            report["threshold"] = choose_threshold(labels, scores)
        report[name] = metrics(labels, scores, report["threshold"])
        report[name]["batch_seconds"] = round(elapsed, 3)
        print(name, report[name], flush=True)
    peak = getattr(psutil.Process().memory_info(), "peak_wset", None)
    report["peak_working_set_mib"] = round(peak / 2**20, 1) if peak else None
    content = json.dumps(report, indent=2, allow_nan=False) + "\n"
    tmp = output / "metrics.part"
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(metadata)
    (RESULTS / f"{arm}.json").write_text(content, encoding="utf-8")


if __name__ == "__main__":
    main()
