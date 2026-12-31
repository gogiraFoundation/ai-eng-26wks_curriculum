"""Hybrid retrieval utilities: BM25, Bedrock KB, RRF, and adapter factories.

Public API:
    BM25Retriever          in-memory sparse retriever backed by ``bm25s``
    BedrockKBRetriever     Amazon Bedrock Knowledge Base retriever returning ``core_N`` IDs
    reciprocal_rank_fusion merge multiple ranked ID lists
    make_hybrid_retriever  build a ``(query, top_k) -> list[str]`` callable
    make_bm25_fn           adapt a ``BM25Retriever`` to that callable shape
    make_bedrock_fn        adapt a ``BedrockKBRetriever`` to that callable shape
"""

from __future__ import annotations

import json
import logging
import math
import os
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, TypeAlias

import bm25s
import boto3

logger = logging.getLogger(__name__)

RetrieveFn: TypeAlias = Callable[[str, int], list[str]]

__all__ = [
    "BM25Retriever",
    "BedrockKBRetriever",
    "RetrieveFn",
    "make_bedrock_fn",
    "make_bm25_fn",
    "make_hybrid_retriever",
    "reciprocal_rank_fusion",
]


def _dedupe_preserve_order(doc_ids: Iterable[str], limit: int) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for doc_id in doc_ids:
        if not doc_id or doc_id in seen:
            continue
        seen.add(doc_id)
        out.append(doc_id)
        if len(out) >= limit:
            break
    return out


# ---------------------------------------------------------------------------
# BM25 retriever
# ---------------------------------------------------------------------------

class BM25Retriever:
    """In-memory sparse retriever backed by ``bm25s``.

    Accepts ``doc_id``/``id``/``_id`` and ``content``/``text``/``body``/``chunk``
    fields so ``CORE_DOCS``, generated distractors, and hand-built fixtures work
    without schema translation.
    """

    _ID_KEYS = ("doc_id", "id", "_id")
    _TEXT_KEYS = ("content", "text", "body", "chunk")

    def __init__(self, docs: Iterable[Mapping[str, Any]], stopwords: str | None = "en"):
        doc_list = list(docs)
        if not doc_list:
            raise ValueError("BM25Retriever requires at least one document.")

        self.docs = doc_list
        self.doc_ids: list[str] = [self._pick_id(d) for d in doc_list]
        self.stopwords = stopwords

        corpus_texts = [self._pick_text(d) for d in doc_list]
        corpus_tokens = bm25s.tokenize(
            corpus_texts, stopwords=stopwords, show_progress=False
        )
        self.retriever = bm25s.BM25()
        self.retriever.index(corpus_tokens)

    @classmethod
    def _pick_id(cls, d: Mapping[str, Any]) -> str:
        for key in cls._ID_KEYS:
            if key in d and d[key] is not None:
                return str(d[key])
        raise KeyError(f"Document has no id field (tried {cls._ID_KEYS}): {d!r}")

    @classmethod
    def _pick_text(cls, d: Mapping[str, Any]) -> str:
        for key in cls._TEXT_KEYS:
            if key in d and d[key] is not None:
                return str(d[key])
        raise KeyError(f"Document has no text field (tried {cls._TEXT_KEYS}): {d!r}")

    def __len__(self) -> int:
        return len(self.doc_ids)

    def retrieve(self, query: str, top_k: int = 10) -> list[str]:
        """Return up to ``top_k`` document IDs ranked by BM25 score."""
        if top_k <= 0 or not query.strip():
            return []

        fetch_k = min(len(self.doc_ids), top_k)
        query_tokens = bm25s.tokenize(
            [query], stopwords=self.stopwords, show_progress=False
        )
        results, _ = self.retriever.retrieve(query_tokens, k=fetch_k, show_progress=False)
        return [self.doc_ids[int(idx)] for idx in results[0]]


# ---------------------------------------------------------------------------
# Amazon Bedrock Knowledge Base retriever
# ---------------------------------------------------------------------------

class BedrockKBRetriever:
    """Retriever backed by Amazon Bedrock Knowledge Base ``retrieve`` API.

    Maps returned S3 URIs or chunk metadata back to canonical ``core_N`` IDs.
    """

    def __init__(
        self,
        knowledge_base_id: str | None = None,
        uri_to_doc_id: Mapping[str, str] | None = None,
        region_name: str | None = None,
        client: Any | None = None,
    ):
        kb_id = knowledge_base_id or os.environ.get("BEDROCK_KB_ID")
        if not kb_id:
            raise ValueError(
                "knowledge_base_id is required (pass explicitly or set BEDROCK_KB_ID)."
            )
        self.knowledge_base_id = kb_id
        self.region_name = (
            region_name
            or os.environ.get("AWS_REGION")
            or os.environ.get("AWS_DEFAULT_REGION")
        )
        self.uri_to_doc_id: dict[str, str] = {
            str(k): str(v) for k, v in (uri_to_doc_id or {}).items()
        }
        self.unmapped_results = 0
        self.client = client or boto3.client(
            "bedrock-agent-runtime", region_name=self.region_name
        )

    def __len__(self) -> int:
        # Mapped URI count rather than remote KB chunk count; useful for pool sizing.
        return len(self.uri_to_doc_id)

    @classmethod
    def from_mapping_file(
        cls,
        mapping_path: str | Path,
        knowledge_base_id: str | None = None,
        region_name: str | None = None,
        client: Any | None = None,
    ) -> BedrockKBRetriever:
        path = Path(mapping_path)
        if not path.is_file():
            raise FileNotFoundError(f"Bedrock URI map not found: {path}")

        raw = json.loads(path.read_text(encoding="utf-8"))
        uri_map: dict[str, str] = {}

        if isinstance(raw, list):
            for row in raw:
                if isinstance(row, Mapping) and "s3_uri" in row and "doc_id" in row:
                    uri_map[str(row["s3_uri"])] = str(row["doc_id"])
        elif isinstance(raw, dict):
            for k, v in raw.items():
                if isinstance(v, str) and str(k).startswith("s3://"):
                    uri_map[str(k)] = v
                elif isinstance(v, Mapping) and "s3_uri" in v:
                    uri_map[str(v["s3_uri"])] = str(k)
        else:
            raise ValueError(
                f"Unrecognised URI map shape in {path}: {type(raw).__name__}"
            )

        if not uri_map:
            raise ValueError(f"Loaded 0 URI->doc_id mappings from {path}")

        return cls(
            knowledge_base_id=knowledge_base_id,
            uri_to_doc_id=uri_map,
            region_name=region_name,
            client=client,
        )

    def _resolve_doc_id(self, item: Mapping[str, Any]) -> str | None:
        metadata = item.get("metadata")
        if isinstance(metadata, Mapping):
            for key in ("doc_id", "core_id", "id"):
                if key in metadata and metadata[key]:
                    return str(metadata[key])

        location = item.get("location")
        if isinstance(location, Mapping):
            s3_loc = location.get("s3Location")
            if isinstance(s3_loc, Mapping):
                uri = s3_loc.get("uri")
                if isinstance(uri, str):
                    if uri in self.uri_to_doc_id:
                        return self.uri_to_doc_id[uri]
                    stem = Path(uri).stem
                    if stem.startswith("core_"):
                        return stem
                    self.unmapped_results += 1
                    logger.warning("Bedrock URI not mapped: %s", uri)
                    return None

        self.unmapped_results += 1
        logger.warning("Bedrock result has no resolvable doc id: %r", item)
        return None

    def retrieve(self, query: str, top_k: int = 10) -> list[str]:
        """Return up to ``top_k`` deduplicated ``core_N`` document IDs."""
        if top_k <= 0 or not query.strip():
            return []

        number_of_results = min(100, top_k * 2)
        response = self.client.retrieve(
            knowledgeBaseId=self.knowledge_base_id,
            retrievalQuery={"text": query},
            retrievalConfiguration={
                "vectorSearchConfiguration": {"numberOfResults": number_of_results}
            },
        )
        resolved = [
            doc_id
            for item in response.get("retrievalResults", [])
            if (doc_id := self._resolve_doc_id(item)) is not None
        ]
        return _dedupe_preserve_order(resolved, limit=top_k)


# ---------------------------------------------------------------------------
# Reciprocal Rank Fusion
# ---------------------------------------------------------------------------

def reciprocal_rank_fusion(
    ranked_lists: Sequence[Sequence[str]],
    k: int = 60,
    top_k: int = 10,
    tie_break_list: int | None = None,
) -> list[str]:
    """Merge multiple ranked ID lists via Reciprocal Rank Fusion."""
    if k < 0:
        raise ValueError(f"RRF k must be non-negative, got {k}")
    if top_k <= 0 or not ranked_lists:
        return []
    if tie_break_list is not None and not 0 <= tie_break_list < len(ranked_lists):
        raise IndexError(
            f"tie_break_list={tie_break_list} out of range for "
            f"{len(ranked_lists)} ranked lists"
        )

    rrf_scores: dict[str, float] = defaultdict(float)
    best_rank: dict[str, int] = {}

    for doc_list in ranked_lists:
        for rank, doc_id in enumerate(doc_list, start=1):
            rrf_scores[doc_id] += 1.0 / (k + rank)
            prev = best_rank.get(doc_id)
            if prev is None or rank < prev:
                best_rank[doc_id] = rank

    tie_rank: dict[str, int] = {}
    if tie_break_list is not None:
        for rank, doc_id in enumerate(ranked_lists[tie_break_list], start=1):
            tie_rank[doc_id] = rank

    def sort_key(item: tuple[str, float]) -> tuple[float, float | int, str]:
        doc_id, score = item
        secondary: float | int = (
            tie_rank.get(doc_id, math.inf)
            if tie_break_list is not None
            else best_rank.get(doc_id, math.inf)
        )
        return (-score, secondary, doc_id)

    ordered = sorted(rrf_scores.items(), key=sort_key)
    return [doc_id for doc_id, _ in ordered[:top_k]]


# ---------------------------------------------------------------------------
# Hybrid retriever factory & adapters
# ---------------------------------------------------------------------------

def make_hybrid_retriever(
    dense_fn: RetrieveFn,
    bm25_fn: RetrieveFn,
    rrf_k: int = 60,
    candidate_pool: int = 20,
) -> RetrieveFn:
    """Build a ``retrieve_fn(query, top_k) -> list[str]`` using RRF."""
    if candidate_pool <= 0:
        raise ValueError(f"candidate_pool must be positive, got {candidate_pool}")

    def hybrid_retrieve(query: str, top_k: int) -> list[str]:
        if top_k <= 0 or not query.strip():
            return []
        fetch_k = max(top_k, candidate_pool)
        dense_ids = dense_fn(query, fetch_k)
        bm25_ids = bm25_fn(query, fetch_k)
        return reciprocal_rank_fusion(
            [dense_ids, bm25_ids], k=rrf_k, top_k=top_k
        )

    return hybrid_retrieve


def make_bm25_fn(retriever: BM25Retriever) -> RetrieveFn:
    """Adapt a ``BM25Retriever`` into ``(query, top_k) -> list[str]``."""
    return retriever.retrieve


def make_bedrock_fn(retriever: BedrockKBRetriever) -> RetrieveFn:
    """Adapt a ``BedrockKBRetriever`` into ``(query, top_k) -> list[str]``."""
    return retriever.retrieve

    
