# src/vectors_search/ann_benchmark.py

# script to benchmark HNSW and IVFFlat indexes
# using Postgres with pgvector
# and SentenceTransformer for embeddings
# and numpy for random numbers
# and psycopg for database connection
# and pgvector for vector operations
# and sentence_transformers for embeddings
# and numpy for random numbers
# and psycopg for database connection


import time
import numpy as np
import psycopg
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

# 1. Generate 50,000 realistic 384d vectors quickly
base_topics = [
    "Vector databases store high-dimensional embeddings for fast similarity search.",
    "Hierarchical Navigable Small World graphs use multi-layer skip lists for routing.",
    "Cosine similarity measures the angle between two normalized vectors.",
    "IVFFlat partitions vectors into Voronoi cells using k-means clustering.",
    "Apple Silicon Macs accelerate local transformer inference via unified memory.",
    "Chunking splits long documents into smaller segments before embedding.",
    "Postgres pgvector supports L2, inner product, and cosine distance operators.",
    "Quantization compresses float32 embeddings into int8 or binary representations.",
]
queries = [
    "How does HNSW graph routing work?",
    "Comparing IVFFlat and HNSW indexes",
    "Measuring cosine distance in Postgres",
    "Running embedding models locally on Mac",
    "Compressing vector memory footprint",
] * 10  # 50 queries for stable latency averaging

model = SentenceTransformer("all-MiniLM-L6-v2")
base_embs = model.encode(base_topics, normalize_embeddings=True)
query_embeddings = model.encode(queries, normalize_embeddings=True)

# Expand 8 base embeddings into 50,000 distinct unit vectors
rng = np.random.default_rng(42)
N_ROWS = 50_000
repeats = N_ROWS // len(base_embs)
doc_embeddings = np.repeat(base_embs, repeats, axis=0)
doc_embeddings += rng.normal(0, 0.15, size=doc_embeddings.shape).astype(np.float32)
doc_embeddings /= np.linalg.norm(doc_embeddings, axis=1, keepdims=True)

# 2. Connect to local pgvector Docker container & bulk load 50,000 rows
conn = psycopg.connect("postgresql://postgres:postgres@localhost:5433/postgres", autocommit=True)
conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")
register_vector(conn)

conn.execute("DROP TABLE IF EXISTS docs;")
conn.execute("CREATE TABLE docs (id int PRIMARY KEY, embedding vector(384));")

with conn.cursor() as cur:
    with cur.copy("COPY docs (id, embedding) FROM STDIN WITH (FORMAT BINARY)") as copy:
        copy.set_types(["int4", "vector"])
        for idx, emb in enumerate(doc_embeddings):
            copy.write_row((idx, emb))

conn.execute("ANALYZE docs;")

def run_queries(q_embs, mode="exact", param=None):
    latencies_ms = []
    results = []
    with conn.cursor() as cur:
        cur.execute("BEGIN;")
        if mode == "exact":
            cur.execute("SET LOCAL enable_indexscan = off;")
        elif mode == "hnsw":
            cur.execute("SET LOCAL enable_seqscan = off;")
            cur.execute(f"SET LOCAL hnsw.ef_search = {param};")
        elif mode == "ivfflat":
            cur.execute("SET LOCAL enable_seqscan = off;")
            cur.execute(f"SET LOCAL ivfflat.probes = {param};")
        
        for q in q_embs:
            t0 = time.perf_counter()
            cur.execute("SELECT id FROM docs ORDER BY embedding <#> %s LIMIT 10;", (q,))
            rows = [r[0] for r in cur.fetchall()]
            latencies_ms.append((time.perf_counter() - t0) * 1000)
            results.append(set(rows))
        cur.execute("COMMIT;")
    return np.mean(latencies_ms), results

def get_index_size(index_name):
    with conn.cursor() as cur:
        cur.execute("SELECT pg_size_pretty(pg_relation_size(%s));", (index_name,))
        return cur.fetchone()[0]

# 3. Baseline: Exact Search (Sequential Scan over 50,000 rows)
exact_latency, exact_top10 = run_queries(query_embeddings, mode="exact")

print(f"{'Index / Method':<30} | {'Build (s)':<9} | {'Size':<8} | {'Latency (ms)':<12} | {'Recall@10':<9}")
print("-" * 80)
print(f"{'Exact Search (Seq Scan)':<30} | {'0.00':<9} | {'0 bytes':<8} | {exact_latency:<12.3f} | {'1.000':<9}")

# 4. Benchmark HNSW (m = 16, ef_search = 10, 40, 100)
# rerun for different values of m and ef_search (m = 32, ef_search = 124)
t0 = time.perf_counter()
conn.execute("""
    CREATE INDEX docs_hnsw_idx ON docs 
    USING hnsw (embedding vector_ip_ops) 
    WITH (m = 32, ef_construction = 124);
""")
hnsw_build = time.perf_counter() - t0
hnsw_size = get_index_size("docs_hnsw_idx")

for ef in [10, 40, 124]:
    lat, top10 = run_queries(query_embeddings, mode="hnsw", param=ef)
    rec = np.mean([len(ex & ap) / 10.0 for ex, ap in zip(exact_top10, top10)])
    print(f"{f'HNSW (m=16, ef_search={ef})':<30} | {hnsw_build:<9.2f} | {hnsw_size:<8} | {lat:<12.3f} | {rec:<9.3f}")

conn.execute("DROP INDEX docs_hnsw_idx;")

# 5. Benchmark IVFFlat (lists = 32, probes = 1, 5, 10)
t0 = time.perf_counter()
conn.execute("""
    CREATE INDEX docs_ivf_idx ON docs 
    USING ivfflat (embedding vector_ip_ops) 
    WITH (lists = 32);
""")
ivf_build = time.perf_counter() - t0
ivf_size = get_index_size("docs_ivf_idx")

for probes in [1, 5, 10]:
    lat, top10 = run_queries(query_embeddings, mode="ivfflat", param=probes)
    rec = np.mean([len(ex & ap) / 10.0 for ex, ap in zip(exact_top10, top10)])
    print(f"{f'IVFFlat (lists=32, probes={probes})':<30} | {ivf_build:<9.2f} | {ivf_size:<8} | {lat:<12.3f} | {rec:<9.3f}")

conn.close()