# src/vectors_search/search_api.py
"""FastAPI semantic search service backed by local pgvector."""

import time
from contextlib import asynccontextmanager
from typing import Any, Optional

import psycopg
from fastapi import FastAPI, HTTPException
from pgvector.psycopg import register_vector
from pydantic import BaseModel, Field, model_validator

from src.embeddings import Embeddings

DB_URL = "postgresql://postgres:postgres@localhost:5433/postgres"
MODEL_NAME = "all-MiniLM-L6-v2"

state: dict[str, Any] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    state["embeddings"] = Embeddings(MODEL_NAME)

    conn = psycopg.connect(DB_URL, autocommit=True)
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    register_vector(conn)
    
    # Drop table on startup to ensure schema matches the fts column definition
    conn.execute("DROP TABLE IF EXISTS search_docs;")
    
    conn.execute("""
        CREATE TABLE search_docs (
            doc_id   text PRIMARY KEY,
            content  text NOT NULL,
            metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
            embedding vector(384) NOT NULL,
            fts tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED
        );
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS search_docs_hnsw_idx
        ON search_docs USING hnsw (embedding vector_ip_ops)
        WITH (m = 16, ef_construction = 64);
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS search_docs_meta_idx ON search_docs USING gin (metadata);")
    conn.execute("CREATE INDEX IF NOT EXISTS search_docs_fts_idx  ON search_docs USING gin (fts);")
    state["conn"] = conn
    yield
    conn.close()


app = FastAPI(title="Local Semantic Search API", lifespan=lifespan)


# ---- Pydantic models -------------------------------------------------------

class DocumentIn(BaseModel):
    doc_id: str
    content: str
    category: str = "general"
    metadata: dict[str, Any] = Field(default_factory=dict)


class SearchRequest(BaseModel):
    query: str
    top_k: int = Field(default=5, ge=1, le=50)
    ef_search: int = Field(default=40, ge=1, le=500)
    filter_category: Optional[str] = None
    exact_scan: bool = False

    @model_validator(mode="after")
    def _ef_ge_k(self):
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
    cosine_sim: float


class SearchResponse(BaseModel):
    query: str
    latency_ms: float
    results: list[SearchHit]


# ---- Endpoints -------------------------------------------------------------

@app.get("/health")
def health():
    with state["conn"].cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM search_docs;")
        count = cur.fetchone()[0]
    return {"status": "ok", "model": MODEL_NAME, "indexed_docs": count}


@app.post("/ingest")
def ingest(docs: list[DocumentIn]):
    if not docs:
        raise HTTPException(status_code=400, detail="Document list cannot be empty.")

    embeddings = state["embeddings"].embed_documents([d.content for d in docs])

    with state["conn"].cursor() as cur:
        for doc, emb in zip(docs, embeddings):
            meta = {**doc.metadata, "category": doc.category}
            cur.execute(
                """
                INSERT INTO search_docs (doc_id, content, metadata, embedding)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (doc_id) DO UPDATE
                SET content   = EXCLUDED.content,
                    metadata  = EXCLUDED.metadata,
                    embedding = EXCLUDED.embedding;
                """,
                (doc.doc_id, doc.content, psycopg.types.json.Jsonb(meta), emb),
            )
    state["conn"].execute("ANALYZE search_docs;")
    return {"ingested": len(docs)}


@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest):
    t0 = time.perf_counter()

    q_vec = state["embeddings"].embed(req.query)

    sql = """
        SELECT doc_id, content, metadata, ((embedding <#> %s::vector) * -1)::float AS cosine_sim
        FROM search_docs
        {where}
        ORDER BY embedding <#> %s::vector
        LIMIT %s;
    """
    where = "WHERE metadata->>'category' = %s" if req.filter_category else ""
    params: list[Any] = [q_vec]
    if req.filter_category:
        params.append(req.filter_category)
    params += [q_vec, req.top_k]

    with state["conn"].cursor() as cur, state["conn"].transaction():
        if req.exact_scan:
            cur.execute("SET LOCAL enable_indexscan    = off;")
            cur.execute("SET LOCAL enable_indexonlyscan = off;")
            cur.execute("SET LOCAL enable_bitmapscan   = off;")
        else:
            cur.execute("SET LOCAL enable_seqscan = off;")
            cur.execute("SELECT set_config('hnsw.ef_search', %s, true);", (str(req.ef_search),))
            cur.execute("SET LOCAL hnsw.iterative_scan = strict_order;")

        cur.execute(sql.format(where=where), params)
        rows = cur.fetchall()

    latency_ms = round((time.perf_counter() - t0) * 1000, 3)
    hits = [
        SearchHit(
            doc_id=r[0],
            content=r[1],
            metadata=r[2],
            cosine_sim=round(float(r[3]), 4),
        )
        for r in rows
    ]
    return SearchResponse(query=req.query, latency_ms=latency_ms, results=hits)