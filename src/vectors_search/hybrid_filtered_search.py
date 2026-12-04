# src/vectors_search/hybrid_filtered_search.py

# script to perform hybrid filtered search
# using Postgres with pgvector
# and SentenceTransformer for embeddings
# and numpy for random numbers
# and psycopg for database connection
# and pgvector for vector operations
# and sentence_transformers for embeddings
# and numpy for random numbers
# and psycopg for database connection
import psycopg
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb
from src.embeddings import Embeddings

# ---- 1. Embeddings wrapper -------------------------------------------------
emb_wrapper = Embeddings("all-MiniLM-L6-v2")

# ---- 2. Documents ----------------------------------------------------------
documents = [
    {
        "content": "Amazon S3 Vectors stores up to 2 billion vectors per index with pay-as-you-go pricing in eu-north-1.",
        "meta": {"service": "s3-vectors", "region": "eu-north-1", "year": 2026, "tier": "serverless"},
    },
    {
        "content": "Postgres pgvector supports HNSW indexing, halfvec quantization, and iterative index scans for filtered queries.",
        "meta": {"service": "pgvector", "region": "local", "year": 2026, "tier": "open-source"},
    },
    {
        "content": "OpenSearch Serverless NextGen collections provide 32x vector compression and sub-50ms latency.",
        "meta": {"service": "opensearch", "region": "eu-north-1", "year": 2026, "tier": "serverless"},
    },
    {
        "content": "Aurora PostgreSQL integrates directly with Amazon Bedrock Knowledge Bases using RDS Data API and Secrets Manager.",
        "meta": {"service": "aurora", "region": "eu-north-1", "year": 2025, "tier": "managed-db"},
    },
    {
        "content": "Error code ERR-9042 occurs when HNSW maintenance_work_mem is exceeded during parallel index builds.",
        "meta": {"service": "pgvector", "region": "local", "year": 2026, "tier": "troubleshooting"},
    },
    {
        "content": "IVFFlat divides vectors into Voronoi cells using k-means clustering and requires tuning probes at query time.",
        "meta": {"service": "pgvector", "region": "local", "year": 2024, "tier": "open-source"},
    },
]

doc_texts = [d["content"] for d in documents]
embeddings = emb_wrapper.embed_documents(doc_texts)

# ---- 3. Connect + schema ---------------------------------------------------
DSN = "postgresql://postgres:postgres@localhost:5433/postgres"

with psycopg.connect(DSN, autocommit=True) as conn:
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    register_vector(conn)

    conn.execute("DROP TABLE IF EXISTS kb_chunks;")
    conn.execute("""
        CREATE TABLE kb_chunks (
            id serial PRIMARY KEY,
            content text NOT NULL,
            metadata jsonb NOT NULL,
            embedding vector(384) NOT NULL,
            fts tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED
        );
    """)

    with conn.cursor() as cur:
        for doc, emb in zip(documents, embeddings):
            cur.execute(
                "INSERT INTO kb_chunks (content, metadata, embedding) VALUES (%s, %s, %s);",
                (doc["content"], Jsonb(doc["meta"]), emb),
            )

    # HNSW for cosine (== inner product since vectors are normalized)
    conn.execute("CREATE INDEX ON kb_chunks USING hnsw (embedding vector_cosine_ops);")
    conn.execute("CREATE INDEX ON kb_chunks USING gin (metadata);")
    conn.execute("CREATE INDEX ON kb_chunks USING gin (fts);")

    # ---- 4. Test A: filtered vector search ---------------------------------
    query_text = "How do I store cheap serverless vectors in Stockholm?"
    query_vec = emb_wrapper.embed(query_text)   # 1-D array, no [0]

    print("=== 1. FILTERED VECTOR SEARCH (region='eu-north-1' AND year >= 2026) ===")
    with conn.transaction():                    # real transaction block
        with conn.cursor() as cur:
            cur.execute("SET LOCAL hnsw.iterative_scan = strict_order;")
            cur.execute("""
                SELECT id,
                       metadata->>'service' AS service,
                       ROUND((1 - (embedding <=> %s))::numeric, 3) AS cosine_sim,
                       content
                FROM kb_chunks
                WHERE metadata->>'region' = 'eu-north-1'
                  AND (metadata->>'year')::int >= 2026
                ORDER BY embedding <=> %s
                LIMIT 3;
            """, (query_vec, query_vec))
            for row in cur.fetchall():
                print(f"  [ID {row[0]} | {row[1]} | cos={row[2]}] {row[3]}")

    # ---- 5. Test B: hybrid search (dense + BM25 via RRF) -------------------
    hybrid_query = "ERR-9042 memory limit during index creation"
    hybrid_vec = emb_wrapper.embed(hybrid_query)

    print("\n=== 2. HYBRID SEARCH (semantic + exact keyword, RRF) ===")
    with conn.cursor() as cur:
        cur.execute("""
            WITH semantic AS (
                SELECT id,
                       ROW_NUMBER() OVER (ORDER BY embedding <=> %s) AS rank
                FROM kb_chunks
                ORDER BY embedding <=> %s
                LIMIT 10
            ),
            keyword AS (
                SELECT id,
                       ROW_NUMBER() OVER (
                           ORDER BY ts_rank_cd(fts, websearch_to_tsquery('english', %s)) DESC
                       ) AS rank
                FROM kb_chunks
                WHERE fts @@ websearch_to_tsquery('english', %s)
                LIMIT 10
            )
            SELECT k.id,
                   ROUND((
                       COALESCE(1.0 / (60 + s.rank), 0.0)
                     + COALESCE(1.0 / (60 + kw.rank), 0.0)
                   )::numeric, 4) AS rrf_score,
                   k.content
            FROM kb_chunks k
            LEFT JOIN semantic s  ON k.id = s.id
            LEFT JOIN keyword  kw ON k.id = kw.id
            WHERE s.id IS NOT NULL OR kw.id IS NOT NULL
            ORDER BY rrf_score DESC
            LIMIT 3;
        """, (hybrid_vec, hybrid_vec, hybrid_query, hybrid_query))
        for row in cur.fetchall():
            print(f"  [ID {row[0]} | RRF={row[1]}] {row[2]}")