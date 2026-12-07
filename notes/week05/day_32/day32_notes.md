# Day 32 Lab Log: Hybrid Search — Dense Vectors + BM25 via RRF & Filtered HNSW

**Topic:** Managed AWS vector stores (ADR-002) + local hybrid search, JSONB metadata filtering, HNSW iterative scans, and Reciprocal Rank Fusion (RRF)  
**Deliverables:** 
* Architecture Decision Record: `docs/adr-002-vector-store.md`
* Working hybrid & filtered search script: `src/vectors_search/hybrid_filtered_search.py`  

**Depends on:** Day 31 `pgvector` HNSW benchmark, local PostgreSQL 17 container on port `5433`, custom `Embeddings` wrapper (`src/embeddings/`)

---

## Task Status

- [x] Compared AWS managed vector stores (`eu-north-1`) against local `pgvector` in `docs/adr-002-vector-store.md`
- [x] Database schema created with `vector(384)`, `JSONB` metadata, and generated `tsvector` (`fts`)
- [x] HNSW index, `JSONB` GIN index, and Full-Text Search GIN index created
- [x] Filtered vector search verified with `hnsw.iterative_scan = strict_order`
- [x] Hybrid search combining dense semantic search and keyword matching via RRF executed on port `5433`
- [x] Self-check answered (S3 Vectors vs. OpenSearch Serverless trade-offs)

---

## Experiment Setup & Rules

* **Database:** Local PostgreSQL 17 via Docker (`pgvector/pgvector:pg17`, port `5433`)
* **Dataset:** 6 synthetic knowledge-base chunks containing exact error codes (`ERR-9042`), Postgres parameters (`maintenance_work_mem`), and `JSONB` metadata (`service`, `region`, `year`, `tier`)
* **Embedding Model:** `all-MiniLM-L6-v2` (`normalize_embeddings=True`, 384d)
* **Scoring:** Reciprocal Rank Fusion (RRF) with constant k = 60, fusing top-10 semantic (`<#>`) and top-10 keyword (`ts_rank_cd`) candidates

---

## Layout & Architecture

```text
├── docs/
│   └── adr-002-vector-store.md                 # Local pgvector vs. Amazon S3 Vectors (eu-north-1)
└── src/
    ├── embeddings/                             # Local SentenceTransformer wrapper
    └── vectors_search/
        ├── ann_benchmark.py                    # Day 31: Exact vs. HNSW vs. IVFFlat benchmark
        └── hybrid_filtered_search.py           # Day 32: JSONB filtered HNSW + RRF hybrid search
```

---

## Lessons Learned & Diagnostics

1. **Iterative Scan Prevents Silent Under-Fetching:**  
   Without `SET LOCAL hnsw.iterative_scan = strict_order`, `pgvector` applies `ef_search` and `LIMIT` *before* evaluating the `WHERE` clause—silently returning fewer rows than requested (or zero) when selective `JSONB` filters discard top graph neighbors.
2. **Diagnosing RRF Scores (`0.0164` vs. `0.0328`):**  
   With $k = 60$, a Rank #1 match on a single path yields $\frac{1}{60 + 1} = 0.0164$, while a Rank #1 match across *both* semantic and keyword paths sums to $0.0328$. Seeing `0.0164` in Test 2 immediately flagged that only one path fired for that document.
3. **Tokenizer Mismatches on Technical Identifiers:**  
   Postgres's `'english'` dictionary stems words and splits hyphenated codes (`ERR-9042`) and underscored parameters (`maintenance_work_mem`), causing `websearch_to_tsquery` to miss exact identifier lookups. Using `'simple'` dictionary tokenization (`to_tsvector('simple', content)`) preserves exact technical tokens without aggressive stemming.
4. **Verify Per-Path Contributions:**  
   Hybrid search only outperforms single-mode retrieval when both paths contribute candidates; logging separate `semantic_rank` and `keyword_rank` columns alongside the fused RRF score prevents silent lexical misses.

---

## Status / Correction (7 Dec 2026)

- **Lesson 3 not applied in code.** The note recommends `to_tsvector('simple', …)` for exact identifiers, but `hybrid_filtered_search.py` and `search_api.py` still use `'english'` for both the generated `fts` column and `websearch_to_tsquery`. Change the column and queries, or mark the lesson as a TODO.
- **Small demo, no recorded output.** The dataset is 6 synthetic chunks and no result output is pasted here, so this shows the behaviour (iterative scans, RRF score arithmetic) rather than a quality measurement.
- **ADR-002** carried a stale "Bedrock is blocked" statement; it is corrected in `docs/adr-002-vector-store.md`.
