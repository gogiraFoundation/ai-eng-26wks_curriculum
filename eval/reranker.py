import time
from typing import Callable, Optional

import numpy as np
from sentence_transformers import CrossEncoder


class CrossEncoderReranker:
    """Second-stage cross-encoder reranker over candidate doc_ids."""

    def __init__(
        self,
        docs: list[dict],
        model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2",
        device: Optional[str] = None,
        batch_size: int = 32,
    ):
        # Map doc_id -> text (supports both 'content' and 'text' keys)
        self.id_to_text: dict[str, str] = {
            d["doc_id"]: (d.get("content") or d.get("text") or "").strip()
            for d in docs
            if d.get("doc_id")
        }
        self.batch_size = batch_size
        self.model = CrossEncoder(model_name, device=device)

    def rerank_with_scores(
        self,
        query: str,
        candidate_ids: list[str],
        top_k: int = 10,
    ) -> list[tuple[str, float]]:
        """Return up to top_k (doc_id, score) pairs sorted by descending score."""
        if not candidate_ids or top_k <= 0 or not query.strip():
            return []

        seen: set[str] = set()
        valid_ids: list[str] = []
        pairs: list[tuple[str, str]] = []

        for doc_id in candidate_ids:
            if doc_id in seen:
                continue
            seen.add(doc_id)
            text = self.id_to_text.get(doc_id, "")
            if text:
                valid_ids.append(doc_id)
                pairs.append((query, text))

        if not pairs:
            return []

        scores = self.model.predict(
            pairs,
            batch_size=self.batch_size,
            show_progress_bar=False,
        )
        ranked = sorted(
            ((doc_id, float(score)) for doc_id, score in zip(valid_ids, scores)),
            key=lambda item: item[1],
            reverse=True,
        )
        return ranked[:top_k]

    def rerank(
        self,
        query: str,
        candidate_ids: list[str],
        top_k: int = 10,
    ) -> list[str]:
        """Return up to top_k reranked doc_ids."""
        return [
            doc_id
            for doc_id, _ in self.rerank_with_scores(query, candidate_ids, top_k=top_k)
        ]


def make_reranked_retriever(
    base_retrieve_fn: Callable[[str, int], list[str]],
    reranker: CrossEncoderReranker,
    candidate_pool: int = 20,
) -> Callable[[str, int], list[str]]:
    """Wrap a first-stage retrieve_fn(query, k) with cross-encoder reranking."""

    def retrieve_and_rerank(query: str, top_k: int) -> list[str]:
        fetch_k = max(top_k, candidate_pool)
        candidates = base_retrieve_fn(query, fetch_k)
        return reranker.rerank(query, candidates, top_k=top_k)

    return retrieve_and_rerank


class LatencyTracker:
    """Record per-query wall-clock latency in ms and compute p50 / p95."""

    def __init__(self, retrieve_fn: Callable[[str, int], list[str]]):
        self.retrieve_fn = retrieve_fn
        self.latencies_ms: list[float] = []

    def __call__(self, query: str, top_k: int) -> list[str]:
        t0 = time.perf_counter()
        try:
            return self.retrieve_fn(query, top_k)
        finally:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            self.latencies_ms.append(elapsed_ms)

    def summary(self) -> dict[str, float]:
        if not self.latencies_ms:
            return {"count": 0.0, "p50_ms": 0.0, "p95_ms": 0.0, "mean_ms": 0.0}
        arr = np.array(self.latencies_ms, dtype=float)
        return {
            "count": float(len(arr)),
            "p50_ms": float(np.percentile(arr, 50)),
            "p95_ms": float(np.percentile(arr, 95)),
            "mean_ms": float(np.mean(arr)),
        }