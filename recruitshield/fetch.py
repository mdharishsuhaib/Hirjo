"""Download only public, versioned training inputs. Never send submitted offers."""

import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import requests

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "data" / "fake_job_postings.csv"
CSV_SHA = "59253295129d8b6a27607f9904f7d4ddf4dbb0ee35e079c7eb51b58b5e62bf60"
KAGGLE = (
    "https://api.kaggle.com/v1/datasets/download/shivamb/"
    "real-or-fake-fake-jobposting-prediction?datasetVersionNumber=1"
)
BASE = ROOT / "data" / "bert-small"
MODEL = "google/bert_uncased_L-2_H-128_A-2"
REVISION = "30b0a37ccaaa32f332884b96992754e246e48c5f"
WEIGHTS_SHA = "7fb69ad9f6866d8983183c930e33828f326470bf6ad8bbb2ad4ed957a92e9414"


def check(content: bytes, digest: str) -> None:
    if sha256(content).hexdigest() != digest:
        raise ValueError("Unexpected SHA-256; check the source/version before proceeding.")


def fetch(path: Path, url: str, digest: str | None = None) -> None:
    if path.exists():
        if digest:
            check(path.read_bytes(), digest)
        print(f"Using {path}")
        return
    print(f"Fetching {path}", flush=True)
    response = requests.get(url, timeout=(10, 120))
    response.raise_for_status()
    content = response.content
    if path == CSV:
        with ZipFile(BytesIO(content)) as archive:
            if archive.getinfo(path.name).file_size != 50_061_601:
                raise ValueError("Unexpected CSV size")
            content = archive.read(path.name)
    if digest:
        check(content, digest)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_bytes(content)
    tmp.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=["dataset", "bert", "all"], default="all", nargs="?")
    source = parser.parse_args().source
    if source in ("all", "dataset"):
        fetch(CSV, KAGGLE, CSV_SHA)
    if source in ("all", "bert"):
        for name in ("config.json", "vocab.txt", "model.safetensors"):
            url = f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{name}"
            fetch(BASE / name, url, WEIGHTS_SHA if name == "model.safetensors" else None)


if __name__ == "__main__":
    main()
