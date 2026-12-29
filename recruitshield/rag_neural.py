"""Local BERT embeddings for research retrieval. Does not change the live checker."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import faiss
import numpy as np

from .fetch import BASE

NEURAL_MODEL_DIR = BASE


def neural_available(path: Path = NEURAL_MODEL_DIR) -> bool:
    return (path / "model.safetensors").exists() and (path / "vocab.txt").exists()


@lru_cache(maxsize=1)
def _load_encoder(path: str = str(NEURAL_MODEL_DIR)):
    import torch
    from transformers import BertModel, BertTokenizerFast

    model_dir = Path(path)
    if not neural_available(model_dir):
        raise FileNotFoundError(
            "Neural retrieval needs the pinned BERT checkpoint. Run: python -m recruitshield.fetch bert"
        )
    tokenizer = BertTokenizerFast.from_pretrained(model_dir, local_files_only=True)
    model = BertModel.from_pretrained(model_dir, local_files_only=True, use_safetensors=True)
    model.eval()
    return tokenizer, model, torch


def encode_texts(texts: list[str]) -> np.ndarray:
    tokenizer, model, torch = _load_encoder()
    vectors = []
    with torch.inference_mode():
        for start in range(0, len(texts), 8):
            batch = tokenizer(
                texts[start:start + 8],
                truncation=True,
                max_length=128,
                padding=True,
                return_tensors="pt",
            )
            hidden = model(**batch).last_hidden_state
            mask = batch["attention_mask"].unsqueeze(-1)
            summed = (hidden * mask).sum(dim=1)
            counts = mask.sum(dim=1).clamp(min=1)
            pooled = summed / counts
            vectors.append(pooled.cpu().numpy().astype(np.float32))
    matrix = np.vstack(vectors) if vectors else np.zeros((0, 128), dtype=np.float32)
    faiss.normalize_L2(matrix)
    return matrix


class NeuralRAGIndex:
    """FAISS inner-product index over mean-pooled BERT token embeddings."""

    def __init__(self, texts: list[str]) -> None:
        if not texts:
            raise ValueError("Advisory corpus cannot be empty.")
        self.vectors = encode_texts(texts)
        self.dim = int(self.vectors.shape[1])
        self.index = faiss.IndexFlatIP(self.dim)
        self.index.add(self.vectors)

    def scores(self, query: str) -> np.ndarray:
        query_vec = encode_texts([query])
        raw, indices = self.index.search(query_vec, self.vectors.shape[0])
        out = np.zeros(self.vectors.shape[0], dtype=np.float32)
        for score, idx in zip(raw[0], indices[0]):
            if idx >= 0:
                out[idx] = max(0.0, float(score))
        return out


@lru_cache(maxsize=1)
def get_neural_index(texts: tuple[str, ...]) -> NeuralRAGIndex:
    return NeuralRAGIndex(list(texts))
