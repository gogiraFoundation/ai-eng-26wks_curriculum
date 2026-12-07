# Day 30: Choosing an Embedding Model & Evaluation

**Objective:** Learn how to select embedding models by balancing benchmark performance (MTEB), operational costs, dimensions, context lengths, and infrastructure limits. Budget **75 minutes**.

---

## Study Plan & Tasks

### 1. MTEB Leaderboard Navigation (20 Minutes)
- **Task:** Browse the [MTEB Embedding Leaderboard](https://huggingface.co/spaces/mteb/leaderboard).
- **Focus:** Filter by **Retrieval** task, model size, and license to identify models you can run locally on Apple Silicon (MPS).

### 2. Model Documentation Reading (20 Minutes)
- **Task:** Read documentation for models like Amazon Titan Text Embeddings V2 or open-source alternatives.
- **Focus:** Pay attention to native dimensions, token limits, vector normalization, and task prefix requirements.

### 3. Practical Comparison & Overlap Analysis (35 Minutes)
- **Task:** Embed a document corpus using two different architectures (`all-MiniLM-L6-v2` vs. `all-mpnet-base-v2`) and compute **Overlap@5** across test queries.
- **Implementation:** Measure top-k agreement, inspect model disagreements, and visualize scoring distribution using Matplotlib.

---

## Model Comparison Table

| Model | Dimensions | Cost per 1K Docs (approx.) | MTEB Retrieval / Score | Context Length | Key Trade-offs |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`all-MiniLM-L6-v2`** | 384 | No per-token API charge (self-hosted) | ~42 (Lower tier) | 256 tokens | Extremely fast and lightweight; weak on long texts and complex domains. |
| **`all-mpnet-base-v2`** | 768 | No per-token API charge (self-hosted) | ~57.8 | 512 tokens | Stronger semantic depth and higher baseline accuracy than MiniLM; excellent local baseline. |
| **`nomic-embed-text-v1.5`** | 768 (Matryoshka: down to 64) | No per-token API charge (self-hosted) | ~62.3 | 8,192 tokens | Open-source, long context, excellent performance-to-size ratio. Requires prompt prefixes (`search_query:` / `search_document:`). |
| **`text-embedding-3-small`** | 1,536 (flexible) | ~$0.00002 / doc ($0.02 / 1M tokens) | ~62.3 | 8,192 tokens | Cost-effective API model, fast, strong general performance. |

---

## Practical Experiment: Overlap@5 Evaluation Results

Using a custom 20-sentence corpus and 5 semantic queries, we compared `all-MiniLM-L6-v2` against `all-mpnet-base-v2`:

### Results at a Glance

| Query | Overlap@5 | Top-1 Agreement? | Notes |
| :--- | :---: | :---: | :--- |
| **1. Distance between vectors** | 0.80 | Yes | Docs 1 & 2 swapped positions between models. |
| **2. Running models on a MacBook** | 0.80 | Yes | Perfect agreement on doc 6 (Apple Silicon unified memory). |
| **3. Splitting files for RAG** | 0.80 | Yes | Perfect agreement on doc 3 (Chunking). |
| **4. Reducing storage size** | 0.60 | No | Divergence: MiniLM ranked Quantization (#7) first; MPNet ranked Vector Databases (#0) first. |
| **5. Max token limit** | 0.80 | Yes | Identical top score (0.590) on doc 15. |

* **Average Overlap@5:** **0.76** (mean of 5 queries over a 20-sentence corpus: a small, hand-built sample, so indicative only)
* **Mean Cross-Rank:** ~1.2 to 1.4 (When one model picks a top-1 document, the other model ranks it on average within the top 1.5 results).

---

## Key Takeaways from Empirical Analysis

1. **Agreement on Signal, Divergence at the Margin:** Two different embedding architectures naturally agree on clear-cut queries where the semantic signal is unambiguous. Disagreements almost exclusively live in ranks 4–5, where multiple documents are "somewhat relevant."
2. **Disagreement as Signal (Query 4 Case Study):** 
   - Query 4 (*"Reducing vector storage size without losing accuracy"*) yielded a 0.60 overlap and a top-1 split. 
   - MiniLM prioritized per-vector size reduction (**Quantization**), while MPNet prioritized database-level indexing (**Vector Databases**). 
   - *Insight:* Model disagreement often signals **query ambiguity** rather than a model bug. A multi-model ensemble or reranker can surface this nuance.
3. **Amazon Titan & Advanced Model Insights:**
   - **Flexible Dimensions (Matryoshka):** Models like Nomic and Titan allow you to truncate dimensions (e.g., from 1,024 down to 512 or 256) to drastically reduce vector database storage costs with minimal quality drop.
   - **Normalization by Default:** Native normalization enables fast Dot Product calculations in vector databases while preserving exact Cosine Similarity rankings.

---

## Check Yourself: Core Concept

> **Question:** For your corpus, what matters more: embedding quality, or how you chunk the text?

**Answer:** 
While a high-performing model improves semantic matching, **how you chunk the text is usually more critical to retrieval success**. 
- If your chunking strategy splits sentences mid-thought, isolates context from necessary definitions, or exceeds the model's optimal window, no embedding model can retrieve what isn't properly captured. 
- Effective chunking paired with a solid mid-tier model almost always outperforms a state-of-the-art model applied to poorly segmented text.

---

## Status / Correction (7 Dec 2026)

- **Sample size:** the overlap table is 20 sentences and 5 queries (hand-built), so it's indicative only. "Disagreement almost exclusively lives in ranks 4–5" isn't supported by it: Query 4 disagrees at rank 1.
- **Syllabus mismatch:** the task was a local model vs Titan on 200 docs and 10 queries. This run compares MiniLM with MPNet; Titan was not compared.
- **Model table:** the "MTEB Retrieval / Score" column may mix metrics (MiniLM's ~42 looks like a Retrieval-task score, the others like overall averages) and none of it was re-checked against the leaderboard. Check it before relying on it. The `text-embedding-3-small` price was also not re-verified.
- **Cost wording:** "Free (Self-hosted)" is now "No per-token API charge (self-hosted)". Running locally still costs hardware and power.
