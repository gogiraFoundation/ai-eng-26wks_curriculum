from __future__ import annotations

from collections import defaultdict
from typing import Callable, Sequence

import bm25s


# ---------------------------------------------------------------------------
# BM25 retriever
# ---------------------------------------------------------------------------

class BM25Retriever:
    """In-memory sparse retriever backed by bm25s.

    Accepts the project's canonical doc schema (``doc_id`` / ``content``) as well
    as the terse ``id`` / ``text`` spelling, so ``eval_recall.CORE_DOCS``,
    generated distractors, and hand-built fixtures all work unchanged.
    """

    _ID_KEYS = ("doc_id", "id", "_id")
    _TEXT_KEYS = ("content", "text", "body", "chunk")

    def __init__(self, docs: Sequence[dict], stopwords: str | None = "en"):
        """
        Args:
            docs: List of dicts, each with an id under one of
                ``doc_id``/``id``/``_id`` and text under one of
                ``content``/``text``/``body``/``chunk``.
            stopwords: Language code passed to bm25s.tokenize, or None to disable.
        """
        if not docs:
            raise ValueError("BM25Retriever requires at least one document.")

        self.docs = list(docs)
        self.doc_ids = [self._pick_id(d) for d in self.docs]
        corpus_texts = [self._pick_text(d) for d in self.docs]
        self.stopwords = stopwords

        corpus_tokens = bm25s.tokenize(
            corpus_texts, stopwords=stopwords, show_progress=False
        )
        self.retriever = bm25s.BM25()
        self.retriever.index(corpus_tokens)

    @classmethod
    def _pick_id(cls, d: dict) -> str:
        for key in cls._ID_KEYS:
            if key in d:
                return str(d[key])
        raise KeyError(f"Document has no id field (tried {cls._ID_KEYS}): {d!r}")

    @classmethod
    def _pick_text(cls, d: dict) -> str:
        for key in cls._TEXT_KEYS:
            if key in d:
                return d[key]
        raise KeyError(f"Document has no text field (tried {cls._TEXT_KEYS}): {d!r}")

    def __len__(self) -> int:
        return len(self.doc_ids)

    def retrieve(self, query: str, top_k: int = 10) -> list[str]:
        """Returns up to ``top_k`` document IDs ranked by BM25 score."""
        k = min(top_k, len(self.doc_ids))
        if k <= 0:
            return []

        query_tokens = bm25s.tokenize(
            [query], stopwords=self.stopwords, show_progress=False
        )
        results, _ = self.retriever.retrieve(query_tokens, k=k, show_progress=False)

        # results[0] holds integer indices into self.doc_ids
        return [self.doc_ids[int(idx)] for idx in results[0]]


# ---------------------------------------------------------------------------
# Reciprocal Rank Fusion
# ---------------------------------------------------------------------------

def reciprocal_rank_fusion(
    ranked_lists: Sequence[Sequence[str]],
    k: int = 60,
    top_k: int = 10,
) -> list[str]:
    """Merges multiple ranked ID lists via RRF.

    score(d) = sum(1 / (k + rank)) over every list where ``d`` appears,
    with ``rank`` 1-indexed. ``k`` dampens the influence of top ranks.
    """
    if k < 0:
        raise ValueError(f"RRF k must be non-negative, got {k}")

    rrf_scores: dict[str, float] = defaultdict(float)
    for doc_list in ranked_lists:
        for rank, doc_id in enumerate(doc_list, start=1):
            rrf_scores[doc_id] += 1.0 / (k + rank)

    ordered = sorted(rrf_scores.items(), key=lambda item: item[1], reverse=True)
    return [doc_id for doc_id, _ in ordered[:top_k]]


# ---------------------------------------------------------------------------
# Hybrid retriever factory
# ---------------------------------------------------------------------------

def make_hybrid_retriever(
    dense_fn: Callable[[str, int], list[str]],
    bm25_fn: Callable[[str, int], list[str]],
    rrf_k: int = 60,
    candidate_pool: int = 20,
) -> Callable[[str, int], list[str]]:
    """Builds a ``retrieve_fn(query, top_k)`` compatible with ``evaluate_retriever``.

    Each backend is queried for ``max(top_k, candidate_pool)`` candidates so
    that documents ranked just outside the fused top-``top_k`` in a single list
    can still bubble up after fusion.
    """
    if candidate_pool <= 0:
        raise ValueError(f"candidate_pool must be positive, got {candidate_pool}")

    def hybrid_retrieve(query: str, top_k: int) -> list[str]:
        fetch_k = max(top_k, candidate_pool)
        dense_ids = dense_fn(query, fetch_k)
        bm25_ids = bm25_fn(query, fetch_k)
        return reciprocal_rank_fusion([dense_ids, bm25_ids], k=rrf_k, top_k=top_k)

    return hybrid_retrieve


# ---------------------------------------------------------------------------
# Adapter
# ---------------------------------------------------------------------------

def make_bm25_fn(retriever: BM25Retriever) -> Callable[[str, int], list[str]]:
    """Adapts a ``BM25Retriever`` into the ``(query, top_k) -> list[str]`` shape
    that ``make_hybrid_retriever`` and ``evaluate_retriever`` expect.
    """
    return retriever.retrieve