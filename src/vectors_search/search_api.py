# src/vectors_search/search_api.py
"""FastAPI semantic & hybrid search service backed by pgvector.

Endpoints
---------
GET  /health        — readiness check + indexed doc count
POST /ingest        — upsert documents (idempotent on doc_id)
DELETE /vectors     — delete all chunks for a source_key
POST /search        — dense HNSW (default), exact scan, or hybrid RRF

Lifespan
--------
On startup:
  1. Enable the ``vector`` extension via a plain connection (no
     ``register_vector``) — otherwise the pool's ``configure`` callback
     fails with "vector type not found" before ``CREATE EXTENSION`` runs.
  2. Open the connection pool. Its ``configure`` callback registers the
     vector type on every connection.
  3. Create the ``search_docs`` table and indexes if they don't exist.
"""

import os
import time
from contextlib import asynccontextmanager
from typing import Any, Optional

import psycopg
from fastapi import FastAPI, HTTPException
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field, model_validator

from src.embeddings import Embeddings

DB_URL = os.getenv(
    "DATABASE_URL", "postgresql://postgres:postgres@localhost:5433/postgres"
)
MODEL_NAME = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "384"))

state: dict[str, Any] = {}


def _configure_conn(conn) -> None:
    register_vector(conn)


@asynccontextmanager
async def lifespan(app: FastAPI):
    state["embeddings"] = Embeddings(MODEL_NAME)

    # 1. Enable pgvector with a plain connection that does NOT call
    #    register_vector. The pool's configure callback can't succeed
    #    until the type exists, so this has to happen first.
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")

    # 2. Open the pool — register_vector now works on every connection.
    pool = ConnectionPool(
        conninfo=DB_URL,
        min_size=2,
        max_size=10,
        kwargs={"autocommit": True},
        configure=_configure_conn,
        open=True,
    )

    # 3. Create the schema and indexes (idempotent).
    with pool.connection() as conn:
        conn.execute(f"""
            CREATE TABLE IF NOT EXISTS search_docs (
                doc_id      text PRIMARY KEY,
                source_key  text,
                chunk_index integer,
                content     text NOT NULL,
                metadata    jsonb NOT NULL DEFAULT '{{}}'::jsonb,
                embedding   vector({EMBEDDING_DIM}) NOT NULL,
                fts         tsvector GENERATED ALWAYS AS (
                    to_tsvector('english', content)
                ) STORED,
                updated_at  timestamptz NOT NULL DEFAULT now()
            );
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS search_docs_hnsw_idx
            ON search_docs USING hnsw (embedding vector_ip_ops)
            WITH (m = 16, ef_construction = 64);
        """)
        # Expression index on metadata->>'category' so filter_category
        # queries don't fall back to a sequential scan. The GIN index on
        # metadata (below) does not accelerate the ->> operator.
        conn.execute("""
            CREATE INDEX IF NOT EXISTS search_docs_category_idx
            ON search_docs ((metadata->>'category'));
        """)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS search_docs_meta_idx "
            "ON search_docs USING gin (metadata);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS search_docs_fts_idx "
            "ON search_docs USING gin (fts);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS search_docs_source_idx "
            "ON search_docs (source_key);"
        )

    state["pool"] = pool
    yield
    pool.close()


app = FastAPI(title="Semantic & Hybrid Search API", lifespan=lifespan)


# ---- Pydantic models -------------------------------------------------------

class DocumentIn(BaseModel):
    doc_id: str
    content: str = Field(..., min_length=1)
    category: str = "general"
    source_key: Optional[str] = None
    chunk_index: Optional[int] = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class IngestRequest(BaseModel):
    docs: list[DocumentIn]
    prune_source_key: Optional[str] = None
    total_chunks: Optional[int] = None


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    top_k: int = Field(default=5, ge=1, le=50)
    ef_search: int = Field(default=40, ge=1, le=500)
    filter_category: Optional[str] = None
    exact_scan: bool = False
    hybrid: bool = False  # dense vector + sparse FTS merged via RRF

    @model_validator(mode="after")
    def _validate_params(self):
        if not self.exact_scan and self.ef_search < self.top_k:
            raise ValueError(
                f"ef_search ({self.ef_search}) must be >= top_k ({self.top_k}) "
                "for HNSW to return enough candidates"
            )
        return self


class SearchHit(BaseModel):
    doc_id: str
    content: str
    metadata: dict[str, Any]
    score: float


class SearchResponse(BaseModel):
    query: str
    mode: str
    latency_ms: float
    results: list[SearchHit]


# ---- Endpoints -------------------------------------------------------------

@app.get("/health")
def health():
    try:
        with state["pool"].connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM search_docs;")
            count = cur.fetchone()[0]
        return {
            "status": "ok",
            "model": MODEL_NAME,
            "indexed_docs": count,
        }
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Database unavailable: {exc}"
        ) from exc


@app.post("/ingest")
def ingest(payload: IngestRequest):
    if not payload.docs:
        raise HTTPException(
            status_code=400, detail="Document list cannot be empty."
        )

    embeddings = state["embeddings"].embed_documents(
        [d.content for d in payload.docs]
    )

    rows = [
        (
            doc.doc_id,
            doc.source_key or doc.metadata.get("source"),
            (
                doc.chunk_index
                if doc.chunk_index is not None
                else doc.metadata.get("chunk_index")
            ),
            doc.content,
            Jsonb({**doc.metadata, "category": doc.category}),
            emb,
        )
        for doc, emb in zip(payload.docs, embeddings)
    ]

    deleted_orphans = 0
    with (
        state["pool"].connection() as conn,
        conn.transaction(),
        conn.cursor() as cur,
    ):
        cur.executemany(
            """
            INSERT INTO search_docs
                (doc_id, source_key, chunk_index, content, metadata, embedding, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, now())
            ON CONFLICT (doc_id) DO UPDATE
            SET source_key  = EXCLUDED.source_key,
                chunk_index = EXCLUDED.chunk_index,
                content     = EXCLUDED.content,
                metadata    = EXCLUDED.metadata,
                embedding   = EXCLUDED.embedding,
                updated_at  = now();
            """,
            rows,
        )

        if (
            payload.prune_source_key is not None
            and payload.total_chunks is not None
        ):
            cur.execute(
                """
                DELETE FROM search_docs
                WHERE source_key = %s AND chunk_index >= %s;
                """,
                (payload.prune_source_key, payload.total_chunks),
            )
            deleted_orphans = cur.rowcount

    return {"ingested": len(rows), "deleted_orphans": deleted_orphans}


@app.delete("/vectors")
def delete_by_source(source: str):
    """Delete all chunks belonging to a deleted S3 object key."""
    with state["pool"].connection() as conn, conn.cursor() as cur:
        cur.execute(
            "DELETE FROM search_docs WHERE source_key = %s;", (source,)
        )
        deleted = cur.rowcount
    return {"source": source, "deleted_chunks": deleted}


@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest):
    t0 = time.perf_counter()
    q_vec = state["embeddings"].embed(req.query)

    where_clause = (
        "WHERE metadata->>'category' = %s" if req.filter_category else ""
    )

    with (
        state["pool"].connection() as conn,
        conn.transaction(),
        conn.cursor() as cur,
    ):
        if req.exact_scan:
            cur.execute("SET LOCAL enable_indexscan     = off;")
            cur.execute("SET LOCAL enable_indexonlyscan = off;")
            cur.execute("SET LOCAL enable_bitmapscan    = off;")
        else:
            cur.execute("SET LOCAL enable_seqscan = off;")
            cur.execute(
                "SELECT set_config('hnsw.ef_search', %s, true);",
                (str(req.ef_search),),
            )
            cur.execute("SET LOCAL hnsw.iterative_scan = strict_order;")

        if not req.hybrid:
            sql = f"""
                SELECT doc_id, content, metadata,
                       ((embedding <#> %s::vector) * -1)::float AS score
                FROM search_docs
                {where_clause}
                ORDER BY embedding <#> %s::vector
                LIMIT %s;
            """
            params: list[Any] = [q_vec]
            if req.filter_category:
                params.append(req.filter_category)
            params += [q_vec, req.top_k]
            cur.execute(sql, params)
            rows = cur.fetchall()
            mode = "exact_vector" if req.exact_scan else "hnsw_vector"
        else:
            candidate_k = max(req.top_k * 4, 20)
            cat_filter_and = (
                "AND metadata->>'category' = %s"
                if req.filter_category
                else ""
            )
            sql = f"""
                WITH dense AS (
                    SELECT doc_id,
                           ROW_NUMBER() OVER (
                               ORDER BY embedding <#> %s::vector
                           ) AS rank
                    FROM search_docs
                    {where_clause}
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
                    {cat_filter_and}
                    LIMIT %s
                ),
                rrf AS (
                    SELECT
                        COALESCE(d.doc_id, s.doc_id) AS doc_id,
                        (
                            COALESCE(1.0 / (60 + d.rank), 0.0)
                            + COALESCE(1.0 / (60 + s.rank), 0.0)
                        )::float AS score
                    FROM dense d
                    FULL OUTER JOIN sparse s ON d.doc_id = s.doc_id
                )
                SELECT sd.doc_id, sd.content, sd.metadata, rrf.score
                FROM rrf
                JOIN search_docs sd ON sd.doc_id = rrf.doc_id
                ORDER BY rrf.score DESC
                LIMIT %s;
            """
            params = [q_vec]
            if req.filter_category:
                params.append(req.filter_category)
            params += [q_vec, candidate_k, req.query, req.query]
            if req.filter_category:
                params.append(req.filter_category)
            params.append(candidate_k)  # sparse LIMIT
            params.append(req.top_k)    # final LIMIT
            cur.execute(sql, params)
            rows = cur.fetchall()
            mode = "hybrid_rrf"

    latency_ms = round((time.perf_counter() - t0) * 1000, 3)

    results = [
        SearchHit(doc_id=row[0], content=row[1], metadata=row[2], score=row[3])
        for row in rows
    ]

    return SearchResponse(
        query=req.query,
        mode=mode,
        latency_ms=latency_ms,
        results=results,
    )