# Retriever comparison & default architecture report
**Date:** Sat 12 Dec 2026 (Day 48 Build Day) · 3 hours  
**Dataset:** `123` core documents · `104` evaluation queries (broken down by category via `eval/category_breakdown.py`)  
**Grid:** `2` chunking strategies × `5` retrievers (`BM25`, `Dense Embedding`, `Hybrid RRF`, `Hybrid + Reranker`, `Bedrock Knowledge Base`)  
**Code & Artifacts:** `eval/category_breakdown.py` · `eval/export_core_docs.py` · `eval/retrieval_eval.py`  
**References:** [DataTalksClub LLM Zoomcamp](https://github.com/DataTalksClub/llm-zoomcamp) · [Lost in the Middle (Liu et al., 2023)](https://arxiv.org/abs/2307.03172)

---

## Executive summary & chosen default

- **Chosen Default Retriever:** **`<CHOSEN_RETRIEVER>`** with **`<CHOSEN_CHUNKING_STRATEGY>`** chunking *(e.g., Hybrid RRF + Reranker with semantic/recursive chunking)*
- **Why this default wins:**
  - *(Fill in after running grid — e.g., balances exact-ID recall from BM25 with semantic recall from dense embeddings, while lifting top-1/top-3 precision to mitigate "Lost in the Middle" degradation in downstream generation.)*
- **Check yourself — Single biggest improvement:**
  - *(Fill in after running grid — e.g., combining BM25 + dense via RRF over dense-only search, or adding cross-encoder reranking on top-k candidates.)*

---

## Build-day execution plan (180 min)

- [ ] **00–40 min (Unified Interface):** Standardize all 5 retrievers behind a single `.retrieve(query: str, top_k: int) -> list[RetrievedChunk]` interface
- [ ] **40–100 min (Full Grid Run):** Execute `2 chunking strategies × 5 retrievers` across all `104` queries (`123` core docs); map Bedrock KB results via `eval/export_core_docs.py --map-results`
- [ ] **100–140 min (Failure Analysis):** Inspect `10` failure cases using `eval/category_breakdown.py` (focusing on document versioning collisions and exact-ID lookups)
- [ ] **140–180 min (Write-up & Commit):** Complete this report, commit Day 46/48 uncommitted files (`123` core docs, `104` queries, `eval/category_breakdown.py`), and prepare for Day 49 `retrieval-v1.0` tag

---

## Full comparison grid (2 chunking strategies × 5 retrievers)

### Strategy A: `<Chunking Strategy A — e.g., Fixed-size (512 tokens, 64 overlap)>`

| Retriever | Recall@5 | Recall@10 | MRR | nDCG@10 | p50 Latency | p95 Latency |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1. Sparse (`BM25`) | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` |
| 2. Dense (`pgvector`) | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` |
| 3. Hybrid (`BM25` + Dense RRF) | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` |
| 4. Hybrid + Reranker | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` |
| 5. Bedrock Knowledge Base (`Retrieve`) | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` |

### Strategy B: `<Chunking Strategy B — e.g., Markdown/Section-aware chunking>`

| Retriever | Recall@5 | Recall@10 | MRR | nDCG@10 | p50 Latency | p95 Latency |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1. Sparse (`BM25`) | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` |
| 2. Dense (`pgvector`) | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` |
| 3. Hybrid (`BM25` + Dense RRF) | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` |
| 4. Hybrid + Reranker | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` |
| 5. Bedrock Knowledge Base (`Retrieve`) | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` |

---

## Category breakdown (`eval/category_breakdown.py`)

| Query Category | Queries | BM25 MRR | Dense MRR | Hybrid MRR | Reranker MRR | Bedrock KB MRR | Key Pattern |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Exact IDs / Codes | `XX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | Dense struggles on out-of-vocab tokens |
| Document Versioning (Old vs. New) | `XX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | Near-duplicate text causes rank collisions |
| Conceptual / Paraphrased | `XX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | BM25 misses synonyms; Dense excels |
| Multi-hop / Synthesis | `XX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | Requires high `Recall@10` + top-position ordering |

---

## Failure analysis (10 inspected queries)

| # | Query ID & Category | Query Text | Expected Doc | Retrieved Top-1 | Root Cause | Mitigation |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `Q-XX` (Version collision) | `...` | `doc_v2.md` | `doc_v1.md` | High lexical/semantic overlap between v1 and v2 | Metadata version/date filter or recency boost |
| 2 | `Q-XX` (Exact ID) | `...` | `doc_id.md` | `doc_other.md` | Embedding blurs exact identifier tokens | Hybrid RRF weighting toward BM25 |
| 3 | `Q-XX` | `...` | `...` | `...` | *(Fill in)* | *(Fill in)* |
| 4 | `Q-XX` | `...` | `...` | `...` | *(Fill in)* | *(Fill in)* |
| 5 | `Q-XX` | `...` | `...` | `...` | *(Fill in)* | *(Fill in)* |
| 6 | `Q-XX` | `...` | `...` | `...` | *(Fill in)* | *(Fill in)* |
| 7 | `Q-XX` | `...` | `...` | `...` | *(Fill in)* | *(Fill in)* |
| 8 | `Q-XX` | `...` | `...` | `...` | *(Fill in)* | *(Fill in)* |
| 9 | `Q-XX` | `...` | `...` | `...` | *(Fill in)* | *(Fill in)* |
| 10 | `Q-XX` | `...` | `...` | `...` | *(Fill in)* | *(Fill in)* |

### Design takeaway: "Lost in the Middle" & `top_k` sizing
- Per [Lost in the Middle (Liu et al., 2023)](https://arxiv.org/abs/2307.03172), LLM generation accuracy degrades sharply when relevant context sits in the middle of a long prompt rather than at the very start or end.
- Optimizing **MRR / nDCG@5** via reranking—and keeping `top_k` tight (`k = 5` rather than `k = 20`)—places the highest-confidence chunk at rank 1 and avoids diluting context quality.

---

## Commands

```bash
# 1. Map Bedrock KB results to local core doc IDs (if running 5th column)
python eval/export_core_docs.py --map-results

# 2. Run category breakdown across retrievers
python eval/category_breakdown.py --all-metrics

# 3. Commit Day 46 + Day 48 work
git status
git add eval/ reports/retriever-comparison.md
git commit -m "Add 2x5 retriever comparison grid, category breakdown, and failure analysis"
```


# Retriever comparison & default architecture report
**Date:** Sat 12 Dec 2026 (Day 48 Build Day) · 3 hours  
**Dataset:** `403` total documents (`123` core + `280` distractors) · `104` evaluation queries across `13` categories (`eval/category_breakdown.py`)  
**Code & Artifacts:** `eval/category_breakdown.py` · `eval/lexical_search.py` · `eval/export_core_docs.py` · `eval/retrieval_eval.py`  
**References:** [DataTalksClub LLM Zoomcamp](https://github.com) · [Lost in the Middle (Liu et al., 2023)](https://arxiv.org)

---

## Executive summary & chosen default

- **Chosen Default Retriever:** **`Hybrid (BM25 + Dense RRF)`** *(with Reranker as optional precision tier)*
- **Why this default wins:**
  - **Highest overall Recall@5 (`0.990`) and nDCG@10 (`0.935`)** across all 104 queries and 403 documents.
  - **Eliminates single-mode blind spots:** Fixes Dense retrieval's steep drop on `exact_id` queries (`Recall@5` `0.833` → `1.000`, `MRR` `0.628` → `0.875`) while rescuing BM25's complete failure on `cross_lingual` queries (`Recall@5` `0.000` → `0.500`) and improving `paraphrase` MRR (`0.856` → `0.944`).
- **Check yourself — Single biggest improvement:**
  - **Fusing BM25 + Dense embeddings via Reciprocal Rank Fusion (Hybrid)** over Dense-only retrieval delivered the largest jump: **`+0.036` overall MRR** (`0.879` → `0.915`), **`+0.031` nDCG@10** (`0.904` → `0.935`), and **`+0.247` MRR on exact IDs**.

---

## Overall benchmark results (`403` docs, `104` queries)

| Retriever | Recall@5 | Recall@10 | MRR | nDCG@10 | p50 Latency | p95 Latency | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Sparse (`BM25`)** | `0.971` | `0.981` | **`0.923`** | `0.933` | `—` | `—` | Highest raw MRR; fails completely on `cross_lingual` (`0.000`) |
| **2. Dense (local embeddings)** | `0.966` | `0.986` | `0.879` | `0.904` | `—` | `—` | Strong on paraphrases/negation; weak on `exact_id` (`0.628` MRR) |
| **3. Hybrid (`BM25` + Dense RRF)** | **`0.990`** | **`0.990`** | `0.915` | **`0.935`** | `—` | `—` | **Chosen default** — best Recall@5 & nDCG@10 across all categories |
| **4. Hybrid + Reranker** | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `—` | `—` | *(Optional: run `--retrievers rerank` if configured)* |
| **5. Bedrock Knowledge Base** | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `—` | `—` | *(Optional: map via `eval/export_core_docs.py --map-results`)* |

---

## Category breakdown (`eval/category_breakdown.py`)

| Category | Queries (`n`) | BM25 R@5 / MRR | Dense R@5 / MRR | Hybrid R@5 / MRR | Hybrid nDCG@10 | Winner & Pattern |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `overall` | **104** | `0.971` / **`0.923`** | `0.966` / `0.879` | **`0.990`** / `0.915` | **`0.935`** | **Hybrid** wins Recall@5 & nDCG@10 |
| `acronym` | 5 | `1.000` / `0.867` | `1.000` / **`1.000`** | `1.000` / **`1.000`** | `1.000` | **Dense / Hybrid** expand acronyms cleanly |
| `baseline` | 20 | `1.000` / `0.975` | `1.000` / `0.975` | `1.000` / `0.975` | `0.982` | Three-way tie across core baseline queries |
| `cross_lingual` | 2 | `0.000` / `0.000` | **`0.500`** / **`0.125`** | **`0.500`** / `0.100` | `0.193` | **Dense / Hybrid** rescue zero lexical overlap |
| `domain_fact` | 9 | `1.000` / `1.000` | `1.000` / `1.000` | `1.000` / `1.000` | `1.000` | Perfect across all retrievers |
| `exact_id` | 12 | `1.000` / **`0.958`** | `0.833` / `0.628` | `1.000` / `0.875` | `0.908` | **BM25** leads; Hybrid recovers `+0.247` MRR over Dense |
| `long_doc` | 3 | `1.000` / `0.750` | `1.000` / `0.778` | `1.000` / **`1.000`** | `1.000` | **Hybrid** lifts MRR to `1.000` |
| `multi_hop` | 5 | `1.000` / **`1.000`** | `0.900` / `0.767` | `1.000` / `0.800` | `0.847` | **BM25** ranks multi-hop anchors at #1 |
| `multilingual` | 8 | `1.000` / `1.000` | `1.000` / `1.000` | `1.000` / `1.000` | `1.000` | Perfect across all retrievers |
| `near_duplicate` | 8 | `1.000` / **`1.000`** | `1.000` / `0.750` | `1.000` / `0.812` | `0.862` | **BM25** distinguishes subtle lexical diffs better than Dense |
| `negation` | 9 | `0.889` / `0.907` | `1.000` / **`1.000`** | `1.000` / `0.944` | `0.959` | **Dense** captures negated semantics best |
| `paraphrase` | 9 | `1.000` / `0.856` | `1.000` / **`0.944`** | `1.000` / **`0.944`** | `0.959` | **Dense / Hybrid** handle synonym rewording |
| `table_number` | 6 | `1.000` / `1.000` | `1.000` / `1.000` | `1.000` / `1.000` | `1.000` | Perfect across all retrievers |
| `version_conflict` | 8 | `1.000` / `0.812` | `1.000` / `0.812` | `1.000` / `0.812` | `0.862` | **Systematic tie (`0.812` MRR)** — needs metadata/reranking |

---

## Failure analysis & architectural takeaways

### Primary failure modes revealed by the breakdown
1. **`version_conflict` (`n=8`, MRR `0.812` across all retrievers):**
   - `Recall@5` is `1.000` (the right doc is always in top 5), but `MRR = 0.812` means ~3 of 8 queries rank the **stale/older document version at #1** and the current version at #2. Neither lexical nor semantic similarity alone resolves version precedence without metadata filtering (`version` / `updated_at`) or a recency-aware reranker.
2. **`cross_lingual` (`n=2`, Hybrid MRR `0.100`, Recall@5 `0.500`):**
   - BM25 scores `0.000` due to zero token overlap across languages; Dense recovers 1 of 2 queries in top 5 (`0.500`), while RRF slightly dilutes Dense's rank (`0.125` → `0.100`) because BM25 contributes noise.
3. **`near_duplicate` (`n=8`, Dense MRR `0.750` vs. BM25 `1.000`):**
   - Dense embeddings compress near-identical documents into nearly indistinguishable vectors, whereas BM25's exact term-frequency weighting separates them cleanly (`1.000` MRR).
4. **`exact_id` (`n=12`, Dense MRR `0.628` vs. BM25 `0.958`):**
   - Subword tokenization splits alphanumeric IDs into generic tokens in Dense space; Hybrid RRF restores `1.000` Recall@5 and `0.875` MRR.

### "Lost in the Middle" & `top_k` sizing
- Per [Lost in the Middle (Liu et al., 2023)](https://arxiv.org), LLM accuracy degrades when key evidence sits in the middle of long contexts rather than at the start or end.
- Because **Hybrid achieves `0.990` Recall@5**, we can safely cap context injection at **`top_k = 5`** (instead of `top_k = 10`), cutting prompt token cost and keeping relevant chunks at the top of the context window.

---

## Next steps

- [ ] Inspect the exact failing query IDs in `version_conflict`, `cross_lingual`, and `near_duplicate`
- [ ] Run latency benchmark (`p50`/`p95`) and optional reranker / second chunking strategy if needed
- [ ] Commit `eval/` updates and `reports/retriever-comparison.md` ahead of tomorrow's Day 49 `retrieval-v1.0` tag
