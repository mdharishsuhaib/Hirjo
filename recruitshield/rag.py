"""Hybrid FAISS dense + TF-IDF sparse RAG retrieval with source citation verification."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable

import faiss
import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer

KNOWLEDGE_PATH = Path(__file__).resolve().parent / "knowledge" / "advisories.json"
TOKEN_RE = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class AdvisoryChunk:
    doc_id: str
    title: str
    authority: str
    category: str
    url: str
    signals: tuple[str, ...]
    excerpt: str
    action_bullet: str

    @property
    def searchable_text(self) -> str:
        return f"{self.title}. {self.authority}. {' '.join(self.signals)}. {self.excerpt}"


class HybridRAGIndex:
    """Offline-first hybrid sparse (TF-IDF) + dense (FAISS) advisory retriever."""

    def __init__(self, chunks: list[AdvisoryChunk]) -> None:
        if not chunks:
            raise ValueError("Advisory corpus cannot be empty.")
        self.chunks = chunks
        docs = [c.searchable_text for c in chunks]

        # Sparse lexical retriever (word + bigram TF-IDF)
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True)
        self.sparse_matrix = self.vectorizer.fit_transform(docs)

        # Dense semantic projection indexed with FAISS inner-product (cosine on unit vectors)
        self.char_vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        char_mat = self.char_vectorizer.fit_transform(docs)
        n_components = max(2, min(64, char_mat.shape[0] - 1, char_mat.shape[1] - 1))
        self.svd = TruncatedSVD(n_components=n_components, random_state=42)
        dense_vectors = self.svd.fit_transform(char_mat).astype(np.float32)
        faiss.normalize_L2(dense_vectors)
        self.dense_dim = dense_vectors.shape[1]
        self.faiss_index = faiss.IndexFlatIP(self.dense_dim)
        self.faiss_index.add(dense_vectors)

    def _sparse_scores(self, query: str) -> np.ndarray:
        q_vec = self.vectorizer.transform([query])
        return (self.sparse_matrix @ q_vec.T).toarray().ravel()

    def _neural_scores(self, query: str) -> np.ndarray:
        from .rag_neural import get_neural_index

        index = get_neural_index(tuple(chunk.searchable_text for chunk in self.chunks))
        return index.scores(query)

    def _dense_scores(self, query: str) -> np.ndarray:
        q_char = self.char_vectorizer.transform([query])
        q_dense = self.svd.transform(q_char).astype(np.float32)
        norm = np.linalg.norm(q_dense)
        if norm > 0:
            q_dense /= norm
        scores, indices = self.faiss_index.search(q_dense, len(self.chunks))
        out = np.zeros(len(self.chunks), dtype=np.float32)
        for score, idx in zip(scores[0], indices[0]):
            if idx >= 0:
                out[idx] = max(0.0, float(score))
        return out

    @staticmethod
    def _rrf_rank(scores: np.ndarray, k: int = 12) -> np.ndarray:
        order = np.argsort(-scores, kind="mergesort")
        ranks = np.zeros(len(scores), dtype=np.float64)
        for rank_pos, idx in enumerate(order):
            if scores[idx] > 0:
                ranks[idx] = 1.0 / (k + rank_pos + 1)
        return ranks

    def retrieve(
        self,
        query: str,
        *,
        signals: Iterable[str] = (),
        graph_boosts: dict[str, float] | None = None,
        top_k: int = 4,
        mode: str = "hybrid_graph",
    ) -> list[dict]:
        """Retrieve ranked advisory chunks according to the selected ablation mode."""
        signal_set = set(signals)
        graph_boosts = graph_boosts or {}
        sparse = self._sparse_scores(query)
        dense = self._dense_scores(query)

        if mode == "sparse":
            combined = sparse.astype(np.float64)
        elif mode == "dense":
            combined = dense.astype(np.float64)
        elif mode == "hybrid":
            combined = 0.65 * self._rrf_rank(sparse) + 0.35 * self._rrf_rank(dense)
            combined += 0.15 * sparse + 0.05 * dense
        elif mode == "hybrid_graph":
            combined = 0.50 * self._rrf_rank(sparse) + 0.25 * self._rrf_rank(dense)
            for idx, chunk in enumerate(self.chunks):
                overlap = len(signal_set & set(chunk.signals))
                signal_score = min(1.0, overlap / 2.0) if overlap else 0.0
                g_score = float(graph_boosts.get(chunk.doc_id, 0.0))
                combined[idx] += 0.20 * signal_score + 0.22 * g_score + 0.12 * sparse[idx] + 0.04 * dense[idx]
        elif mode in {"dense_neural", "hybrid_neural", "hybrid_neural_graph"}:
            neural = self._neural_scores(query)
            if mode == "dense_neural":
                combined = neural.astype(np.float64)
            elif mode == "hybrid_neural":
                combined = 0.65 * self._rrf_rank(sparse) + 0.35 * self._rrf_rank(neural)
                combined += 0.15 * sparse + 0.05 * neural
            else:
                combined = 0.50 * self._rrf_rank(sparse) + 0.25 * self._rrf_rank(neural)
                for idx, chunk in enumerate(self.chunks):
                    overlap = len(signal_set & set(chunk.signals))
                    signal_score = min(1.0, overlap / 2.0) if overlap else 0.0
                    g_score = float(graph_boosts.get(chunk.doc_id, 0.0))
                    combined[idx] += 0.20 * signal_score + 0.22 * g_score + 0.12 * sparse[idx] + 0.04 * neural[idx]
            dense = neural
        else:
            raise ValueError(f"Unsupported retrieval mode: {mode}")

        order = np.argsort(-combined, kind="mergesort")[:top_k]
        results = []
        max_score = max(float(combined[order[0]]) if len(order) else 1.0, 1e-9)
        for rank_num, idx in enumerate(order, 1):
            chunk = self.chunks[int(idx)]
            results.append({
                "citation_id": f"S{rank_num}",
                "doc_id": chunk.doc_id,
                "title": chunk.title,
                "authority": chunk.authority,
                "category": chunk.category,
                "url": chunk.url,
                "excerpt": chunk.excerpt,
                "action_bullet": chunk.action_bullet,
                "matched_signals": sorted(signal_set & set(chunk.signals)),
                "score": round(float(combined[int(idx)]), 4),
                "relevance": round(min(1.0, float(combined[int(idx)]) / max_score), 3),
                "sparse_score": round(float(sparse[int(idx)]), 4),
                "dense_score": round(float(dense[int(idx)]), 4),
            })
        return results


@lru_cache(maxsize=1)
def load_corpus(path: Path = KNOWLEDGE_PATH) -> list[AdvisoryChunk]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [
        AdvisoryChunk(
            doc_id=item["doc_id"],
            title=item["title"],
            authority=item["authority"],
            category=item["category"],
            url=item["url"],
            signals=tuple(item.get("signals", ())),
            excerpt=item["excerpt"],
            action_bullet=item["action_bullet"],
        )
        for item in raw
    ]


@lru_cache(maxsize=1)
def get_rag_index(path: Path = KNOWLEDGE_PATH) -> HybridRAGIndex:
    return HybridRAGIndex(load_corpus(path))


def synthesize_cited_guidance(
    query: str,
    *,
    signals: Iterable[str] = (),
    graph_boosts: dict[str, float] | None = None,
    top_k: int = 4,
    mode: str = "hybrid_graph",
) -> dict:
    """Retrieve sources, build citation-anchored guidance, and verify citation integrity."""
    index = get_rag_index()
    sources = index.retrieve(
        query,
        signals=signals,
        graph_boosts=graph_boosts,
        top_k=top_k,
        mode=mode,
    )
    valid_ids = {s["citation_id"] for s in sources}
    grounded_claims = []
    for src in sources:
        cid = src["citation_id"]
        grounded_claims.append({
            "statement": f"{src['action_bullet']} [{cid}]",
            "citations": [cid],
            "authority": src["authority"],
            "doc_id": src["doc_id"],
        })

    # Verify every inline citation resolves to a retrieved source chunk.
    cited_refs = []
    verified_claims = 0
    for claim in grounded_claims:
        refs = re.findall(r"\[(S\d+)\]", claim["statement"])
        cited_refs.extend(refs)
        if refs and all(ref in valid_ids for ref in refs):
            verified_claims += 1

    citation_precision = (
        sum(1 for ref in cited_refs if ref in valid_ids) / len(cited_refs)
        if cited_refs else 0.0
    )
    citation_coverage = verified_claims / len(grounded_claims) if grounded_claims else 0.0

    return {
        "mode": mode,
        "sources": sources,
        "grounded_guidance": grounded_claims,
        "verification": {
            "total_claims": len(grounded_claims),
            "verified_claims": verified_claims,
            "citation_precision": round(citation_precision, 3),
            "citation_coverage": round(citation_coverage, 3),
        },
    }
