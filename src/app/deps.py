
from __future__ import annotations

import asyncio
import os
from functools import lru_cache
from typing import Any, Mapping, Sequence

from pgvector.psycopg import register_vector
from psycopg_pool import ConnectionPool

from src.embeddings import Embeddings
from src.gateway.providers import get_provider
from src.gateway.schemas import ChatMessage

DB_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5433/postgres")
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
    """Adapter around ``search_docs`` hybrid RRF query matching ``Retriever`` protocol."""

    def __init__(self, pool: ConnectionPool, embeddings: Embeddings, *, hybrid: bool = True) -> None:
        self._pool = pool
        self._embeddings = embeddings
        self._hybrid = hybrid

    def _query_sync(self, query: str, top_k: int) -> list[dict[str, Any]]:
        q_vec = self._embeddings.embed(query)
        candidate_k = max(top_k * 4, 20)

        with self._pool.connection() as conn, conn.transaction(), conn.cursor() as cur:
            cur.execute("SET LOCAL enable_seqscan = off;")
            cur.execute("SELECT set_config('hnsw.ef_search', %s, true);", (str(max(40, top_k)),))
            cur.execute("SET LOCAL hnsw.iterative_scan = strict_order;")

            if not self._hybrid:
                cur.execute(
                    """
                    SELECT doc_id, content, metadata, source_key
                    FROM search_docs
                    ORDER BY embedding <#> %s::vector
                    LIMIT %s;
                    """,
                    (q_vec, top_k),
                )
            else:
                cur.execute(
                    """
                    WITH dense AS (
                        SELECT doc_id, ROW_NUMBER() OVER (ORDER BY embedding <#> %s::vector) AS rank
                        FROM search_docs
                        ORDER BY embedding <#> %s::vector
                        LIMIT %s
                    ),
                    sparse AS (
                        SELECT doc_id, ROW_NUMBER() OVER (
                            ORDER BY ts_rank_cd(fts, websearch_to_tsquery('english', %s)) DESC
                        ) AS rank
                        FROM search_docs
                        WHERE fts @@ websearch_to_tsquery('english', %s)
                        LIMIT %s
                    ),
                    rrf AS (
                        SELECT
                            COALESCE(d.doc_id, s.doc_id) AS doc_id,
                            (COALESCE(1.0 / (60 + d.rank), 0.0) + COALESCE(1.0 / (60 + s.rank), 0.0))::float AS score
                        FROM dense d
                        FULL OUTER JOIN sparse s ON d.doc_id = s.doc_id
                    )
                    SELECT sd.doc_id, sd.content, sd.metadata, sd.source_key
                    FROM rrf
                    JOIN search_docs sd ON sd.doc_id = rrf.doc_id
                    ORDER BY rrf.score DESC
                    LIMIT %s;
                    """,
                    (q_vec, q_vec, candidate_k, query, query, candidate_k, top_k),
                )
            rows = cur.fetchall()

        chunks: list[dict[str, Any]] = []
        for doc_id, content, metadata, source_key in rows:
            meta = metadata or {}
            source_url = meta.get("source_url") or meta.get("url") or source_key
            chunks.append(
                {
                    "doc_id": doc_id,
                    "text": content,
                    "source_url": source_url if isinstance(source_url, str) else None,
                }
            )
        return chunks

    async def retrieve(self, query: str, *, top_k: int) -> Sequence[Mapping[str, Any]]:
        return await asyncio.to_thread(self._query_sync, query, top_k)


class GatewayLLMClient:
    """Adapter around ``gateway.providers.get_provider`` matching ``LLMClient`` protocol."""

    def __init__(
        self,
        provider_name: str | None = None,
        model: str | None = None,
        temperature: float = 0.0,
        max_tokens: int = 1024,
    ) -> None:
        self._provider_name = provider_name or os.getenv("LLM_PROVIDER", "ollama")
        self._model = model
        self._temperature = temperature
        self._max_tokens = max_tokens

    async def generate(self, *, system_prompt: str, user_prompt: str) -> str:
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
                raise RuntimeError(payload.get("message", "Gateway provider stream error"))
        return "".join(parts)


def get_pgvector_retriever() -> PgVectorHybridRetriever:
    return PgVectorHybridRetriever(_get_pool(), _get_embeddings(), hybrid=True)


def get_gateway_llm_client() -> GatewayLLMClient:
    return GatewayLLMClient()