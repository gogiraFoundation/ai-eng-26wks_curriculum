# src/app/deps.py
"""Async retriever and LLM adapters for the /ask route.

Score exposure (Day 51)
-----------------------
Every chunk returned by :class:`PgVectorHybridRetriever` carries:

* ``score``     — dense cosine similarity in [0, 1]. This is the primary
                  threshold signal: a query whose best ``score`` is below
                  ``MIN_RETRIEVAL_SCORE`` should abstain before the LLM
                  is called.
* ``bm25_hit``  — True if the chunk matched the sparse FTS query. Used
                  as a secondary gate so ``exact_id`` queries (invoice
                  numbers, lot IDs) survive even with low cosine sim.
* ``rrf_score`` — Reciprocal Rank Fusion score (hybrid mode only).
                  Rank-based (``1 / (60 + rank)``), so **not** suitable
                  for thresholding: the max possible value is
                  ``2 / 61 ≈ 0.0328`` and depends only on rank, not
                  similarity. Exposed for debugging, not for gating.

Threshold gating pattern (in ``ask.py``, after ``retrieve`` and before
``_normalise_chunks``)::

    MIN_SCORE = float(os.getenv("MIN_RETRIEVAL_SCORE", "0.45"))
    raw_chunks = [
        c for c in raw_chunks
        if c.get("score", 0.0) >= MIN_SCORE or c.get("bm25_hit")
    ]

The OR on ``bm25_hit`` protects exact-ID queries where cosine similarity
is naturally low (short query, few tokens) but the lexical match is
strong.

Note: ``_normalise_chunks`` in ``ask.py`` drops these score fields before
the verifier runs. Apply the threshold gate **before** normalisation.
"""

from __future__ import annotations

import asyncio
import logging
import os
from functools import lru_cache
from typing import Any, Mapping, Sequence

from pgvector.psycopg import register_vector
from psycopg_pool import ConnectionPool

from src.embeddings import Embeddings
from src.gateway.providers import get_provider
from src.gateway.schemas import ChatMessage

logger = logging.getLogger(__name__)

DB_URL = os.getenv(
    "DATABASE_URL", "postgresql://postgres:postgres@localhost:5433/postgres"
)
MODEL_NAME = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")


def _configure_conn(conn) -> None:
    register_vector(conn)


@lru_cache(maxsize=1)
def _get_pool() -> ConnectionPool:
    return ConnectionPool(
        conninfo=DB_URL,
        min_size=1,
        max_size=5,
        kwargs={"autocommit": True},
        configure=_configure_conn,
        open=True,
    )


@lru_cache(maxsize=1)
def _get_embeddings() -> Embeddings:
    return Embeddings(MODEL_NAME)


class PgVectorHybridRetriever:
    """Adapter around the ``search_docs`` table matching the ``Retriever`` protocol.

    Returns chunks with scores attached (see module docstring). Both
    dense-only and hybrid paths return the same 7-tuple column shape, so
    the result loop is uniform:

    ``(doc_id, content, metadata, source_key, rrf_score, cos_sim, bm25_hit)``

    In dense-only mode ``rrf_score`` is NULL and ``bm25_hit`` is FALSE.
    In hybrid mode sparse-only matches (a doc that ranked high in BM25 but
    not in dense top-K) have ``cos_sim = 0.0`` and ``bm25_hit = True``.
    """

    def __init__(
        self,
        pool: ConnectionPool,
        embeddings: Embeddings,
        *,
        hybrid: bool = True,
    ) -> None:
        self._pool = pool
        self._embeddings = embeddings
        self._hybrid = hybrid

    def _query_sync(self, query: str, top_k: int) -> list[dict[str, Any]]:
        q_vec = self._embeddings.embed(query)
        candidate_k = max(top_k * 4, 20)

        with (
            self._pool.connection() as conn,
            conn.transaction(),
            conn.cursor() as cur,
        ):
            cur.execute("SET LOCAL enable_seqscan = off;")
            cur.execute(
                "SELECT set_config('hnsw.ef_search', %s, true);",
                (str(max(40, top_k)),),
            )
            cur.execute("SET LOCAL hnsw.iterative_scan = strict_order;")

            if not self._hybrid:
                # Dense-only: cos_sim computed in SELECT, ordered by the
                # same expression. rrf_score NULL, bm25_hit FALSE.
                cur.execute(
                    """
                    SELECT doc_id, content, metadata, source_key,
                           NULL::float        AS rrf_score,
                           ((embedding <#> %s::vector) * -1)::float AS cos_sim,
                           FALSE              AS bm25_hit
                    FROM search_docs
                    ORDER BY embedding <#> %s::vector
                    LIMIT %s;
                    """,
                    (q_vec, q_vec, top_k),
                )
            else:
                # Hybrid RRF: cos_sim is computed in the dense CTE and
                # carried through; bm25_hit is true when the doc was in
                # the sparse CTE. Sparse-only matches get cos_sim = 0.0
                # via COALESCE so the threshold gate doesn't NPE.
                cur.execute(
                    """
                    WITH dense AS (
                        SELECT doc_id,
                               ROW_NUMBER() OVER (
                                   ORDER BY embedding <#> %s::vector
                               ) AS rank,
                               ((embedding <#> %s::vector) * -1)::float
                                   AS cos_sim
                        FROM search_docs
                        ORDER BY embedding <#> %s::vector
                        LIMIT %s
                    ),
                    sparse AS (
                        SELECT doc_id,
                               ROW_NUMBER() OVER (
                                   ORDER BY ts_rank_cd(
                                       fts,
                                       websearch_to_tsquery('english', %s)
                                   ) DESC
                               ) AS rank
                        FROM search_docs
                        WHERE fts @@ websearch_to_tsquery('english', %s)
                        LIMIT %s
                    ),
                    rrf AS (
                        SELECT
                            COALESCE(d.doc_id, s.doc_id) AS doc_id,
                            (
                                COALESCE(1.0 / (60 + d.rank), 0.0)
                                + COALESCE(1.0 / (60 + s.rank), 0.0)
                            )::float AS rrf_score,
                            COALESCE(d.cos_sim, 0.0) AS cos_sim,
                            (s.doc_id IS NOT NULL)   AS bm25_hit
                        FROM dense d
                        FULL OUTER JOIN sparse s ON d.doc_id = s.doc_id
                    )
                    SELECT sd.doc_id, sd.content, sd.metadata, sd.source_key,
                           rrf.rrf_score, rrf.cos_sim, rrf.bm25_hit
                    FROM rrf
                    JOIN search_docs sd ON sd.doc_id = rrf.doc_id
                    ORDER BY rrf.rrf_score DESC
                    LIMIT %s;
                    """,
                    (
                        q_vec, q_vec, q_vec, candidate_k,  # dense CTE
                        query, query, candidate_k,         # sparse CTE
                        top_k,                             # final LIMIT
                    ),
                )
            rows = cur.fetchall()

        chunks: list[dict[str, Any]] = []
        for (
            doc_id,
            content,
            metadata,
            source_key,
            rrf_score,
            cos_sim,
            bm25_hit,
        ) in rows:
            meta = metadata or {}
            source_url = (
                meta.get("source_url") or meta.get("url") or source_key
            )
            cos_sim_value = float(cos_sim) if cos_sim is not None else 0.0
            chunks.append({
                "doc_id": doc_id,
                "text": content,
                "source_url": (
                    source_url if isinstance(source_url, str) else None
                ),
                # Score fields — see module docstring.
                "score": cos_sim_value,
                "bm25_hit": bool(bm25_hit),
                "rrf_score": (
                    float(rrf_score) if rrf_score is not None else None
                ),
            })

        if logger.isEnabledFor(logging.DEBUG) and chunks:
            logger.debug(
                "retriever_result",
                extra={
                    "hybrid": self._hybrid,
                    "top_k": top_k,
                    "returned_count": len(chunks),
                    "top_score": max(c["score"] for c in chunks),
                    "bm25_hits": sum(1 for c in chunks if c["bm25_hit"]),
                },
            )
        return chunks

    async def retrieve(
        self, query: str, *, top_k: int
    ) -> Sequence[Mapping[str, Any]]:
        return await asyncio.to_thread(self._query_sync, query, top_k)


class GatewayLLMClient:
    """Adapter around ``gateway.providers.get_provider`` matching the ``LLMClient`` protocol."""

    def __init__(
        self,
        provider_name: str | None = None,
        model: str | None = None,
        temperature: float = 0.0,
        max_tokens: int = 1024,
    ) -> None:
        self._provider_name = provider_name or os.getenv(
            "LLM_PROVIDER", "ollama"
        )
        self._model = model
        self._temperature = temperature
        self._max_tokens = max_tokens

    async def generate(
        self, *, system_prompt: str, user_prompt: str
    ) -> str:
        provider = get_provider(self._provider_name)
        messages = [
            ChatMessage(role="system", content=system_prompt),
            ChatMessage(role="user", content=user_prompt),
        ]
        parts: list[str] = []
        async for kind, payload in provider.stream(
            messages,
            model=self._model,
            temperature=self._temperature,
            max_tokens=self._max_tokens,
        ):
            if kind == "token":
                parts.append(payload["text"])
            elif kind == "error":
                raise RuntimeError(
                    payload.get("message", "Gateway provider stream error")
                )
        return "".join(parts)


def get_pgvector_retriever() -> PgVectorHybridRetriever:
    return PgVectorHybridRetriever(
        _get_pool(), _get_embeddings(), hybrid=True
    )


def get_gateway_llm_client() -> GatewayLLMClient:
    return GatewayLLMClient()