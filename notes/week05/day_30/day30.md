# Day 30: Model Evaluation & Overlap@5 Analysis

**Objective:** Evaluate and compare embedding models (`all-MiniLM-L6-v2` vs. `all-mpnet-base-v2`) using a custom 20-sentence corpus and 5 semantic test queries, analyzing retrieval agreement, rank divergence, and evaluation limitations.

---

## 1. Structuring the Overlap@5 Experiment

To measure how differently models rank retrieval results, we ran a side-by-side comparison script across a controlled 20-sentence corpus:

1. **Baseline Run (`all-MiniLM-L6-v2`):**
   * Encoded corpus and queries with `normalize_embeddings=True`.
   * Stored the top-5 document indices per query via dot-product cosine similarity.
2. **Comparison Run (`all-mpnet-base-v2`):**
   * Encoded corpus and queries using a larger architecture (768-d vs. 384-d).
   * Stored the top-5 document indices per query.
3. **Compute Overlap@5:**
   * Calculated intersection over 5 for each query:
     $$\text{Overlap@5} = \frac{|\text{Top5}_{\text{Model A}} \cap \text{Top5}_{\text{Model B}}|}{5}$$

---

## 2. Results at a Glance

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

## 3. Key Findings: What the Data Actually Demonstrates

### A. Agreement on the Signal, Divergence at the Margin
Two models with different architectures (384-d MiniLM vs. 768-d MPNet) trained on different data will naturally:
* **Agree on obvious matches:** High-confidence queries (like Query 5) yield near-identical top scores because the semantic signal is unambiguous.
* **Disagree at the margins:** Divergence almost exclusively lives in ranks 4–5, where multiple documents are "somewhat relevant" and models weight subtle token interactions differently.

### B. Case Study: Disagreement as Signal (Query 4)
Query 4 (*"Reducing vector storage size without losing accuracy"*) was the sole **0.60 overlap** and the only query with top-1 disagreement:
* **MiniLM ranked doc 7 first** (*Quantization reduces model precision...*), focusing directly on per-vector size reduction.
* **MPNet ranked doc 0 first** (*Vector databases store high-dimensional embeddings...*), interpreting storage size from a broader database-indexing perspective.

> **Key Takeaway:** Model disagreement is often a feature, not a bug. It signals **query ambiguity**. A single-model pipeline would blindly pick one interpretation; multi-model ensembles or rerankers can surface this ambiguity.

---

## 4. Methodological Refinement: Overlap@5 vs. Ranking Metrics

* **The Limitation of Overlap@5:** Overlap@5 treats rank-1 and rank-5 as equally valuable. In a 1:1 mapping corpus, top-1 alignment matters far more than tail overlap. 
* **The Better Approach:** Metrics like **Mean Reciprocal Rank (MRR)** or **Normalized Discounted Cumulative Gain (NDCG@k)** weight matches by exact position, providing a sharper picture of retrieval quality than raw set intersection.

---

## Status / Correction (7 Dec 2026)

- **Sample size:** 20 sentences and 5 queries. The 0.76 average moves by 0.04 per overlapping document on a single query, so don't read it as a model ranking.
- **"Disagreement lives in ranks 4–5":** not supported by the table above. Query 4 disagrees at rank 1, and Query 1 swaps ranks 1 and 2. With 5 queries, treat the claim as a hypothesis.
- **Syllabus mismatch:** the Day 30 task was a local model vs Titan on 200 docs and 10 queries. This run compares two local models (MiniLM vs MPNet) on 20 sentences and 5 queries; Titan was not compared.
