# Day 34 Lab Log: Semantic Search API & Recall Evaluation

**Topic:** FastAPI semantic search service with `pgvector` HNSW index and automated evaluation harness
**Deliverable:** FastAPI service with `/ingest`, `/search`, `/health` + `eval_recall.py` reporting `Recall@5` and `MRR` across 20 evaluation queries
**Code:** `src/vectors_search/search_api.py` + `src/vectors_search/eval_recall.py`
**Theory:** [AlgoMindset 26-week roadmap](https://www.algomindset.com/) · [Varun Vemulapalli Day 34 recap](https://varunvemulapalli.com/blog/day-34.html)
**Depends on:** Day 31 pgvector HNSW benchmark · Day 32 hybrid search & metadata filtering · `Embeddings` wrapper (`src/embeddings/`)

---

## Task Status

- [x] FastAPI service (`src/vectors_search/search_api.py`) with `/ingest`, `/search`, `/health`
- [x] HNSW index on `vector_ip_ops`, consistent with normalized `Embeddings` output
- [x] Iterative scan (`hnsw.iterative_scan = strict_order`) inside transactions for filtered search
- [x] `eval_recall.py` built with 20 core queries + 280 distractor chunks (300 rows total)
- [x] Automated `Recall@5` and `MRR` against exact-scan ground truth
- [x] Self-check answered

---

## Experiment Rules

- **Ground truth:** exact sequential scan (`enable_indexscan = off`, `enable_indexonlyscan = off`, `enable_bitmapscan = off`)
- **Dataset:** 20 core knowledge-base documents (math, RAG, embedding models, AWS, vector indexes, PostgreSQL) + 280 distractor chunks = 300 rows
- **Indexing:** HNSW (`m=16`, `ef_construction=64`) with `vector_ip_ops`; all vectors normalized by the `Embeddings` wrapper
- **Runtime:** local Uvicorn at `http://localhost:8000`, Postgres 17 + `pgvector` on port 5433

---

## Layout

```text
src/
  embeddings/
    embeddings.py
  vectors_search/
    search_api.py
    eval_recall.py