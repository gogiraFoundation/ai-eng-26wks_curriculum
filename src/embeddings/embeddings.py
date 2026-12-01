from __future__ import annotations

import numpy as np
from sentence_transformers import SentenceTransformer, util

DEFAULT_MODEL = "all-MiniLM-L6-v2"


class Embeddings:
    def __init__(self, model_name: str = DEFAULT_MODEL, device: str | None = None):
        self.model = SentenceTransformer(model_name, device=device)

    def embed(self, text: str | list[str], batch_size: int = 32) -> np.ndarray:
        return self.model.encode(
            text, 
            batch_size=batch_size,
            convert_to_numpy=True, 
            normalize_embeddings=True
        )

    def embed_query(self, text: str) -> np.ndarray:
        if hasattr(self.model, "encode_query"):
            return self.model.encode_query(text)
        return self.embed(text)

    def embed_documents(self, docs: list[str], batch_size: int = 32) -> np.ndarray:
        if hasattr(self.model, "encode_document"):
            return self.model.encode_document(docs)
        return self.embed(docs, batch_size=batch_size)

    def search(
        self,
        query: str,
        corpus_embeddings: np.ndarray,
        k: int = 5,
    ) -> list[tuple[int, float]]:
        q = self.embed_query(query)
        hits = util.semantic_search(q, corpus_embeddings, top_k=k)[0]
        return [(h["corpus_id"], float(h["score"])) for h in hits]

    def search_documents(
        self,
        query: str,
        documents: list[str],
        k: int = 5,
        batch_size: int = 32,
    ) -> list[tuple[str, float]]:
        corpus = self.embed_documents(documents, batch_size=batch_size)
        return [(documents[i], s) for i, s in self.search(query, corpus, k=k)]

    def save(self, path: str) -> None:
        self.model.save(path)

    @classmethod
    def load(cls, path: str, device: str | None = None) -> "Embeddings":
        return cls(model_name=path, device=device)

    def __call__(self, text: str | list[str]) -> np.ndarray:
        return self.embed(text)