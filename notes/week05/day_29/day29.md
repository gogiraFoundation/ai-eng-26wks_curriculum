# Day 29: Embeddings & Semantic Similarity

**Objective:** Understand what vector embeddings are, how high-dimensional semantic spaces work, and how to measure distance and similarity between vectors.

---

## Study Plan & Tasks

### 1. Conceptual Reading (30 Minutes)
*   **Reading:** Jay Alammar's [The Illustrated Word2vec](https://jalammar.github.io/illustrated-word2vec/).
*   **Focus:** Understand how words are transformed into dense numerical vectors and how context builds spatial relationships in vector space.

### 2. Practical Coding: Sentence Transformers Quickstart (25 Minutes)
*   **Task:** Follow the [Sentence Transformers Documentation](https://sbert.net/docs/quickstart.html).
*   **Implementation:** 
    *   Use a lightweight model like `all-MiniLM-L6-v2` locally on your Mac.
    *   Embed a small corpus of 20 sentences across diverse domains (e.g., planets, cooking, programming, weather).
    *   Compute and inspect the full $20 \times 20$ cosine similarity matrix.

### 3. Metric Comparison & Theory Note (20 Minutes)
*   **Task:** Write a short reference note comparing distance metrics.
*   **Topics to cover:**
    *   When to use **cosine similarity** vs. **dot product** vs. **L2 (Euclidean) distance**.
    *   What changes geometrically and mathematically when vectors are **normalised** (scaled to a length of 1).

---

## Deliverable

*   **Notebook:** `05-embeddings.ipynb`
*   **Requirements:**
    1. Embed a small corpus of text.
    2. Define at least 5 diverse search queries.
    3. Compute and display the top nearest neighbors for each query using cosine similarity.

---

## Check Yourself: Core Concept

> **Question:** Why does normalising vectors make cosine similarity equal to the dot product?

**Answer:** 
Cosine similarity divides the dot product of two vectors by the product of their lengths:
$$\text{Cosine similarity} = \frac{A \cdot B}{\|A\| \times \|B\|}$$

When vectors are normalised, their lengths ($\|A\|$ and $\|B\|$) become `1`. Plugging those in gives:
$$\text{Cosine similarity} = \frac{A \cdot B}{1 \times 1} = A \cdot B$$

Because dividing by 1 changes nothing, the formula collapses directly into the **dot product**. This is why engineers normalise embeddings ahead of time—it allows vector databases to perform lightning-fast dot product searches while preserving exact cosine similarity rankings.