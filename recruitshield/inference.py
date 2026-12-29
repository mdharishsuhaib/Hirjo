"""Reproduce BERT inference from saved Hugging Face artifacts. Does not retrain."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .dataset import ARTIFACTS, RESULTS
from .fetch import MODEL, REVISION

ARMS = ("bert", "bert_tuned")


def load_report(arm: str) -> dict:
    path = RESULTS / f"{arm}.json"
    if not path.exists():
        raise FileNotFoundError(f"Missing saved metrics for {arm}")
    return json.loads(path.read_text(encoding="utf-8"))


def predict_texts(texts: list[str], arm: str = "bert_tuned") -> list[dict]:
    if arm not in ARMS:
        raise ValueError("arm must be bert or bert_tuned")
    folder = ARTIFACTS / arm
    if not (folder / "model.safetensors").exists():
        raise FileNotFoundError(f"Missing saved {arm} weights in {folder}")
    from . import bert

    bundle = bert.load(folder)
    report = load_report(arm)
    scores = bert.predict_tuned(bundle, texts) if arm == "bert_tuned" else bert.predict(bundle, texts)
    threshold = float(report["threshold"])
    rows = []
    for text, score in zip(texts, scores):
        rows.append({
            "arm": arm,
            "checkpoint": MODEL,
            "revision": REVISION,
            "text": text,
            "uncalibrated_score": float(score),
            "review_threshold": threshold,
            "flagged_for_review": float(score) >= threshold,
            "note": "A ranking score is not a fraud probability and does not verify an employer.",
        })
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", choices=ARMS, default="bert_tuned")
    parser.add_argument("--text", action="append", dest="texts", help="job description to score")
    args = parser.parse_args()
    texts = args.texts or [
        "Pay INR 2500 as a refundable onboarding fee to confirm your position.",
        "Thank you for applying. The interview is on Tuesday at 3 PM on our careers portal.",
    ]
    print(json.dumps(predict_texts(texts, arm=args.arm), indent=2))


if __name__ == "__main__":
    main()
