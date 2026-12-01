# src/embeddings/embeddings.py
"""Embedding utilities: encode text and search over embeddings."""

from __future__ import annotations

import numpy as np
from sentence_transformers import SentenceTransformer, util

DEFAULT_MODEL = "all-MiniLM-L6-v2"


class Embeddings:
    def __init__(self, model_name: str = DEFAULT_MODEL):
        self.model = SentenceTransformer(model_name)

    # ----- encoding -----------------------------------------------------

    def embed(self, text: str | list[str]) -> np.ndarray:
        return self.model.encode(
            text, convert_to_numpy=True, normalize_embeddings=True
        )

    def embed_query(self, text: str) -> np.ndarray:
        """Encode a query. Uses asymmetric encoding when the model supports it."""
        if hasattr(self.model, "encode_query"):
            return self.model.encode_query(text)
        return self.embed(text)

    def embed_documents(self, docs: list[str]) -> np.ndarray:
        """Encode a corpus. Use the SAME method for everything you later search."""
        if hasattr(self.model, "encode_document"):
            return self.model.encode_document(docs)
        return self.embed(docs)

    # ----- search -------------------------------------------------------

    def search(
        self,
        query: str,
        corpus_embeddings: np.ndarray,
        k: int = 5,
    ) -> list[tuple[int, float]]:
        """Top-k (index, score) for `query` against a precomputed corpus.

        `corpus_embeddings` MUST come from `embed_documents()` on the same model,
        otherwise scores are meaningless.
        """
        q = self.embed_query(query)
        hits = util.semantic_search(q, corpus_embeddings, top_k=k)[0]
        return [(h["corpus_id"], float(h["score"])) for h in hits]

    def search_documents(
        self,
        query: str,
        documents: list[str],
        k: int = 5,
    ) -> list[tuple[str, float]]:
        """Convenience: encode the corpus, search, and return (text, score) pairs."""
        corpus = self.embed_documents(documents)
        return [(documents[i], s) for i, s in self.search(query, corpus, k=k)]

    # ----- persistence --------------------------------------------------

    def save(self, path: str) -> None:
        self.model.save(path)

    @classmethod
    def load(cls, path: str) -> "Embeddings":
        return cls(model_name=path)

    # ----- convenience --------------------------------------------------

    def __call__(self, text: str) -> np.ndarray:
        return self.embed(text)