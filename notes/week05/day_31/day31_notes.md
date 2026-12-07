# Day 31 Notes: Approximate Nearest Neighbour Indexes (HNSW and IVF)

**Topic:** Approximate nearest neighbour indexes: HNSW and IVF  
**Study guide:** [day31.md](./day31.md) (the measured runs are in this file)  
**Script:** `src/vectors_search/ann_benchmark.py` (compares Exact Search vs. HNSW vs. IVFFlat on latency and Recall@10 across 50,000 rows)

---

## Task (Completed Locally)

### Objective & Setup
Benchmarked exact sequential scan against **HNSW** (Run 1: `m = 16, ef_construction = 64`; Run 2: `m = 32, ef_construction = 124`) and **IVFFlat** (`lists = 32`, `probes = 1, 5, 10`) using `pgvector` (`pg17`) in Docker mapped to port `5433` on a local Mac (Apple Silicon). Generated **50,000 normalized 384-dimensional vectors** from `all-MiniLM-L6-v2` (expanding 8 base topic embeddings with Gaussian noise, $\sigma = 0.15$) and evaluated 50 queries using negative inner product (`<#>`).

> **Status / Correction (7 Dec 2026):** flagged for follow-up; no numbers below were changed.
> - **Only 5 distinct queries.** `ann_benchmark.py` defines 5 queries and repeats them ×10 ("50 queries"). Recall@10 is an average over 5 distinct queries, all close to the 8 base topics; the ×10 repeat only steadies the latency.
> - **Mostly-noise data.** Each vector is one of 8 base sentence embeddings plus Gaussian noise with σ = 0.15 per dimension, then re-normalised. Over 384 dimensions that noise has an expected norm of about 0.15 × √384 ≈ 2.9 against a signal of norm 1. The low HNSW recall, and the "clean k-means cells" explanation for IVFFlat below, are untested hypotheses about this dataset; don't generalise them to HNSW or IVFFlat on real embeddings.
> - **Suspect copy error.** Run 2 shows exactly 2.325 ms for both `ef_search=40` and `ef_search=124`. Re-run and replace it. The "0.571 → 2.325 ms" and "0.33–2.33 ms" ranges, and the same range in `docs/adr-002-vector-store.md`, inherit it.
> - **Confounded comparison.** "Recall 0.640 → 0.880 from raising `m` and `ef_construction`" compares Run 1 at `ef_search=100` with Run 2 at `ef_search=124`, so `ef_search` changed too.
> - **IVFFlat `lists`.** pgvector's README suggests starting at `rows / 1000` lists for up to 1M rows (about 50 here) and `sqrt(rows)` only above 1M rows, with `probes` starting near `sqrt(lists)`. `lists = 32` is a bit below that guidance, not far below it (sqrt(50,000) ≈ 224 would be the wrong rule at this size). Try about 50.
> - **Noisy timings.** Run 1 shows `probes=5` at 3.484 ms and `probes=10` at 3.548 ms, while Run 2 shows 1.904 ms and 6.394 ms. Each is a single run with no repeats, so treat latency as indicative.

### Commands
```bash
# 1. Start local Postgres 17 with pgvector on port 5433 (avoiding local Postgres on 5432)
docker run -d \
  --name pgvector-bench \
  -e POSTGRES_PASSWORD=postgres \
  -p 5433:5432 \
  pgvector/pgvector:pg17

# 2. Install Python dependencies (quoted for zsh)
pip install "psycopg[binary]" pgvector sentence-transformers numpy

# 3. Run the 50,000-row benchmark script
python src/vectors_search/ann_benchmark.py
```

### Results (50,000 Rows, 384d)

#### Run 1: Default HNSW (`m = 16, ef_construction = 64`) vs. Exact & IVFFlat

| Index / Method | Build Time (s) | Index Size | Avg Latency (ms) | Recall@10 |
| :--- | :--- | :--- | :--- | :--- |
| **Exact Search (Seq Scan)** | 0.00 | 0 bytes | 10.831 | 1.000 |
| **HNSW (`m=16, ef_search=10`)** | 16.45 | 98 MB | 0.330 | 0.180 |
| **HNSW (`m=16, ef_search=40`)** | 16.45 | 98 MB | 0.749 | 0.320 |
| **HNSW (`m=16, ef_search=100`)** | 16.45 | 98 MB | 1.444 | 0.640 |
| **IVFFlat (`lists=32, probes=1`)** | 0.48 | 78 MB | 0.642 | 0.220 |
| **IVFFlat (`lists=32, probes=5`)** | 0.48 | 78 MB | 3.484 | 0.860 |
| **IVFFlat (`lists=32, probes=10`)** | 0.48 | 78 MB | 3.548 | 0.980 |

#### Run 2: Tuned HNSW (`m = 32, ef_construction = 124`) vs. Exact & IVFFlat

| Index / Method | Build Time (s) | Index Size | Avg Latency (ms) | Recall@10 |
| :--- | :--- | :--- | :--- | :--- |
| **Exact Search (Seq Scan)** | 0.00 | 0 bytes | 11.488 | 1.000 |
| **HNSW (`m=32, ef_search=10`)** | 84.97 | 101 MB | 0.571 | 0.260 |
| **HNSW (`m=32, ef_search=40`)** | 84.97 | 101 MB | 2.325 | 0.580 |
| **HNSW (`m=32, ef_search=124`)** | 84.97 | 101 MB | 2.325 | 0.880 |
| **IVFFlat (`lists=32, probes=1`)** | 0.50 | 78 MB | 0.574 | 0.280 |
| **IVFFlat (`lists=32, probes=5`)** | 0.50 | 78 MB | 1.904 | 0.900 |
| **IVFFlat (`lists=32, probes=10`)** | 0.50 | 78 MB | 6.394 | 1.000 |

### Observation

* **Core Trade-offs (`m`, `ef_construction`, and `ef_search`):**
  * Increasing **`m`** (`16` $\rightarrow$ `32`) and **`ef_construction`** (`64` $\rightarrow$ `124`) raised HNSW Recall@10 from **0.640 to 0.880**, but increased index build time by **5.1x** (`16.45s` $\rightarrow$ `84.97s`) and slightly grew index size (`98 MB` $\rightarrow$ `101 MB`).
  * Increasing **`ef_search`** dynamically at query time (`10` $\rightarrow$ `40` $\rightarrow$ `124`) improved Recall@10 from **0.260 to 0.880** with zero extra storage overhead, at the cost of higher query latency (`0.571 ms` $\rightarrow$ `2.325 ms`).
* **Latency Crossover at Scale:** At 50,000 rows, exact sequential scan took **~11 ms** per query, whereas both HNSW (`0.33–2.33 ms`) and IVFFlat (`0.57–6.39 ms`) ran **2x–30x faster**.
* **HNSW vs. IVFFlat Contrast:**
  * **IVFFlat** built **34x–170x faster** than HNSW (`~0.50s` vs. `16.45s–84.97s`), used **~22% less disk/RAM** (`78 MB` vs. `98–101 MB`), and reached **0.980–1.000 Recall@10** at `probes = 10` because the 50,000 vectors were generated around 8 dense base clusters that mapped cleanly to k-means Voronoi cells _(hypothesis, untested; see the correction above)_.
  * **HNSW** delivered the lowest sub-millisecond query latencies (`0.33–0.75 ms`), though heavily clustered synthetic data requires higher `m` and `ef_construction` to prevent graph congestion at cluster boundaries _(hypothesis, untested; see the correction above)_.

### Resources
* [Pinecone: Hierarchical Navigable Small Worlds (HNSW)](https://www.pinecone.io/learn/series/faiss/hnsw/)
* [arXiv:1603.09320 — Efficient and robust approximate nearest neighbor search using HNSW graphs](https://arxiv.org/abs/1603.09320)
* [GitHub: pgvector Documentation (HNSW & IVFFlat)](https://github.com/pgvector/pgvector)
