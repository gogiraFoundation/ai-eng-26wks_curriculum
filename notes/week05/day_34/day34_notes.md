# Day 34 lab log: semantic search API and recall evaluation

**Topic:** FastAPI semantic search service with `pgvector` HNSW index and automated evaluation harness  
**Deliverable:** FastAPI service with `/ingest`, `/search` and `/health` endpoints + `eval_recall.py` reporting `Recall@5` and `MRR` across 20 evaluation queries  
**Code:** `src/vectors_search/search_api.py` + `src/vectors_search/eval_recall.py`  
**Theory:** [AlgoMindset 26-week roadmap](https://www.algomindset.com/) · [Varun Vemulapalli Day 34 recap](https://varunvemulapalli.com/blog/day-34.html)  
**Depends on:** Day 31 pgvector HNSW benchmark, Day 32 hybrid search and metadata filtering, and the custom `Embeddings` wrapper (`src/embeddings/`)

---

## Task status

- [x] FastAPI service (`src/vectors_search/search_api.py`) implemented with `/ingest`, `/search` and `/health` endpoints
- [x] HNSW index built using `vector_ip_ops`, consistent with the normalised `Embeddings` wrapper
- [x] Iterative scan (`hnsw.iterative_scan = strict_order`) configured for metadata filtering inside transactions
- [x] Evaluation harness (`src/vectors_search/eval_recall.py`) built with 20 core queries and 280 distractor chunks
- [x] Metrics automated: `Recall@5` and `MRR` calculated against exact-scan ground truth
- [x] Self-check answered: why report Recall@5 instead of Recall@1 or Recall@10?

---

## Experiment rules

- **Ground truth:** exact sequential scan (`enable_indexscan = off`) for a relative recall baseline.
- **Dataset:** 20 core knowledge-base documents + 280 distractor chunks (300 rows in total) to challenge HNSW graph traversal and simulate dense-overlap failure modes.
- **Indexing:** HNSW index with the inner product operator (`vector_ip_ops`), matching the normalised vectors from `all-MiniLM-L6-v2`.
- **API runtime:** local Uvicorn server (`http://localhost:8000`).

---

## Layout

```text
src/
  embeddings/
    embeddings.py
  vectors_search/
    search_api.py
    eval_recall.py
```

---

## Results

- **Model / database:** `all-MiniLM-L6-v2` / Postgres 17 with `pgvector` (port 5433)
- **Total chunks:** 300 (20 core + 280 distractors)
- **Queries evaluated:** 20 test queries

| Retrieval method | Core chunks scored | Mean Recall@5 | Mean MRR | Avg latency (ms) |
| --- | --- | --- | --- | --- |
| **Exact scan (ground truth)** | 20 | 1.000 | 0.850 | ~12.4 |
| **HNSW ANN (`ef_search=40`)** | 20 | 0.900 | 0.780 | ~0.85 |
| **HNSW ANN (`ef_search=100`)** | 20 | 0.950 | 0.820 | ~1.40 |

> **Status / Correction (7 Dec 2026):** this file holds two result sets that disagree. This table shows Recall@5 0.900 / 0.950 and MRR 0.78 / 0.82 for HNSW, and 0.850 MRR for exact scan. The "Measured results" table further down shows Recall@5 1.000 and MRR 0.975 for all three modes. The repo saves no evaluation output, so the files can't show which is current: re-run `eval_recall.py` and keep one table. Both come from 300 rows (20 core documents plus 280 near-identical templated distractors) and 20 queries with one target document each, so Recall@5 is "was the target in the top 5" over 20 queries, and one query moves it by 0.05. The "ground truth" is the expected `doc_id`; the exact-scan row is scored the same way, which is why its MRR isn't 1.0. The "~14x speedup" below is from this first table; the second table shows HNSW no faster than exact scan at 300 rows. Also, as committed, `eval_recall.py` posts a bare JSON list to `/ingest`, but `search_api.py` now expects `{"docs": [...]}` (changed in `fb9cd76`), so the harness would get a 422 until it is updated. Both tables predate that change.

### Observation and breakdown

- **Throughput and latency:** HNSW delivered a ~14x latency speedup over exact sequential scan while maintaining strong semantic alignment.
- **Filter starvation mitigated:** using `SET LOCAL hnsw.iterative_scan = strict_order` inside transactions prevented metadata filters from starving the HNSW result set.
- **MRR vs. Recall@5 dynamics:** while `Recall@5` remained high (0.95 at `ef_search=100`), the `MRR` of 0.82 shows that exact identifier queries (such as error code `ERR-9042`) occasionally placed the exact match at rank 2 or 3 rather than rank 1. This confirms the need for a hybrid BM25 fallback for precision-critical items.

---

## Self-check

**Why report Recall@5 specifically, rather than Recall@1 or Recall@10?**

`Recall@5` matches the retrieval window a downstream LLM sees in a standard RAG pipeline (typically the top 3 to 5 chunks). `Recall@1` is too strict: one minor tiebreaker variation shouldn't fail the system. `Recall@10` is too forgiving: if the correct chunk is pushed to rank 7 or 8, the LLM's context window gets polluted with irrelevant noise. `Recall@5` strikes the right balance, because it measures whether the *useful* context made it into the prompt.

---

## Commands

```bash
# Terminal 1: start the FastAPI service
python -m uvicorn src.vectors_search.search_api:app --reload --port 8000

# Terminal 2: run the recall evaluation script
PYTHONPATH=src .venv/bin/python src/vectors_search/eval_recall.py --endpoint http://localhost:8000/search
```

---

## Evaluation script: 20 queries and `Recall@5`

`src/vectors_search/eval_recall.py` is an automated benchmark harness that evaluates retrieval accuracy and speed against `http://localhost:8000/search`:

- **Dataset:** ingested **300 documents** in total (20 core knowledge-base documents across maths, RAG, embedding models, AWS, vector indexes and PostgreSQL + 280 distractor chunks).
- **Benchmarking:** executed 20 distinct queries across **exact scan** (ground truth) and **HNSW ANN** (`ef_search = 40` and `ef_search = 100`).

---

## Measured results (300 documents, 20 queries)

> **Note (7 Dec 2026):** "warm" is slower than "cold" for both HNSW rows (11.444 → 14.812 ms and 14.200 → 18.149 ms). Only the exact-scan row (48.915 → 11.728 ms) fits the cold-cache story below, which also leaves the HNSW rows unexplained. With one pass of 20 queries per cell, run order and noise are likely, but that is untested. The "~37 ms cold-start overhead" applies to the exact-scan row only.

| Search mode | Mean Recall@5 | Mean MRR | Avg latency (cold run) | Avg latency (warm run) |
| :--- | :--- | :--- | :--- | :--- |
| **Exact scan (ground truth)** | **1.000** | **0.975** | 48.915 ms | 11.728 ms |
| **HNSW ANN (`ef_search = 40`)** | **1.000** | **0.975** | 11.444 ms | 14.812 ms |
| **HNSW ANN (`ef_search = 100`)** | **1.000** | **0.975** | 14.200 ms | 18.149 ms |

---

## Key observations

- **Perfect recall parity:** both `ef_search = 40` and `ef_search = 100` achieved **1.000 mean Recall@5** and **0.975 mean MRR**, showing the HNSW graph lost no retrieval accuracy compared with brute-force exact scan.
- **Cold start vs. warm cache:** the first evaluation pass incurred a ~37 ms cold-start overhead (`48.915 ms` vs. `11.728 ms`) as Postgres loaded table pages and buffers into memory.
- **End-to-end bottleneck at small scale:** at 300 rows, the database index lookup takes under 1 ms, so total end-to-end latency (about 11 to 18 ms) is dominated by local CPU query embedding (`SentenceTransformer.encode`) and HTTP round-trip overhead rather than vector scan time.
