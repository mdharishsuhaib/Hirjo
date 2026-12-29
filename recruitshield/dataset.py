"""Reproducible, template-grouped EMSCAD partitions."""

import csv
import json
import random
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from .fetch import CSV, CSV_SHA, check

SEED = 42
ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
ARTIFACTS = ROOT / "artifacts"
PARTITIONS = ("train", "validation", "test")


def normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def template(text: str) -> str:
    # Ignore punctuation, numbers and location-specific suffixes when grouping.
    words = re.findall(r"[^\W\d_]+", normalize(text))
    return " ".join(words[:32])


@dataclass(frozen=True)
class Ad:
    job_id: int
    text: str
    label: int


def split(ads: list[Ad]) -> dict[str, list[Ad]]:
    groups = defaultdict(list)
    for ad in ads:
        groups[template(ad.text)].append(ad)
    keys = sorted(groups)
    counts = [(len(groups[k]), sum(a.label for a in groups[k])) for k in keys]
    totals = len(ads), sum(a.label for a in ads)
    # Select by partition size and label balance only; never by model output.
    rng = random.Random(SEED)
    order = list(range(len(keys)))
    cut = round(len(keys) * 0.15)
    best_error = float("inf")
    for _ in range(100):
        rng.shuffle(order)
        blocks = (order[2 * cut:], order[:cut], order[cut:2 * cut])
        error = sum(
            (sum(counts[i][j] for i in block) / total - 0.15) ** 2
            for block in blocks[1:] for j, total in enumerate(totals)
        )
        if error < best_error:
            best, best_error = blocks, error
    return {
        name: sorted((ad for i in block for ad in groups[keys[i]]), key=lambda a: a.job_id)
        for name, block in zip(PARTITIONS, best)
    }


def prepare() -> dict[str, list[Ad]]:
    check(CSV.read_bytes(), CSV_SHA)
    ads = []
    india_rows = 0
    raw_descriptions = set()
    with CSV.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            india_rows += row["location"].partition(",")[0] == "IN"
            raw_descriptions.add(row["description"])
            ads.append(Ad(int(row["job_id"]), normalize(row["description"]), int(row["fraudulent"])))
    if (len(ads), len({a.job_id for a in ads}), sum(a.label for a in ads)) != (17880, 17880, 866):
        raise ValueError("Unexpected EMSCAD rows, IDs or labels")

    parts = split(ads)
    seen = set()
    summary = {
        "csv_sha256": CSV_SHA, "seed": SEED, "india_location_rows": india_rows,
        "unique_raw": len(raw_descriptions), "unique_normalized": len({a.text for a in ads}),
    }
    manifest = ["job_id,split"]
    for name, rows in parts.items():
        keys = {template(a.text) for a in rows}
        positives = sum(a.label for a in rows)
        if keys & seen or not 0 < positives < len(rows):
            raise ValueError(f"Template leakage or missing class in {name}")
        seen.update(keys)
        summary[name] = {"rows": len(rows), "fraud": positives, "templates": len(keys)}
        manifest.extend(f"{a.job_id},{name}" for a in rows)
    content = ("\n".join(manifest) + "\n").encode()
    summary["split_sha256"] = sha256(content).hexdigest()
    ARTIFACTS.mkdir(exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    (ARTIFACTS / "split.csv").write_bytes(content)
    (RESULTS / "dataset.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return parts


if __name__ == "__main__":
    prepare()
    print((RESULTS / "dataset.json").read_text(encoding="utf-8"))
