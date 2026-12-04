# Day 29 Log Notes

**Topic:** What embeddings are and how similarity works

Embeddings are lists of numbers (vectors) that represent the meaning of data—such as words, images, or audio—as coordinates in a high-dimensional space. By turning meaning into geometry, AI systems measure similarity based on how close coordinates sit to one another.

---

## What Are Embeddings?

Think of an embedding as a GPS coordinate for meaning. 

Instead of organizing items alphabetically, an AI organizes them by semantic context:
- **Food neighborhood:** Apple, banana, and orange sit close together.
- **Tech neighborhood:** Laptop, keyboard, and mouse sit near each other.
- **Contextual bridge:** A word like "Apple" (the company) sits between tech and business based on context.

Each piece of data is mapped to a vector of hundreds or thousands of numbers. Each number represents a latent feature (e.g., whether an item is edible, technical, abstract, or animate).

---

## What Is Similarity?

Once concepts are mapped into vector space, similarity is measured as the geometric distance or angle between points.

| Comparison | Map Distance | Similarity Score | Why |
| :--- | :--- | :--- | :--- |
| "Puppy" vs. "Dog" | Very close | High | Near-identical meaning and context |
| "I love coding" vs. "Programming is fun" | Very close | High | Shared meaning with zero overlapping words |
| "Puppy" vs. "Toaster" | Very far | Low | Unrelated meanings and contexts |

> **Note:** AI engineers often use **cosine similarity**, which checks whether two vectors point in the same direction rather than relying solely on straight-line distance.

---

## Why Embeddings Matter in Everyday Life

Because embeddings capture semantic meaning rather than exact keywords, they power modern AI tools:
- **Smarter Search:** Searching "how to get my money back" successfully retrieves the "Refund Policy" page even with zero keyword overlap.
- **Recommendations:** Streaming apps recommend media sitting nearby in vector space.
- **RAG & Chatbots:** Chatbots convert user questions into embeddings to retrieve the most relevant paragraphs from large documents.

---

## How AI Learns Embeddings

AI learns embeddings through massive predictive tasks (fill-in-the-blank games) without manual labeling:
1. **Random Initialization:** Words start with random vectors scattered across space.
2. **Prediction Game:** The model predicts masked words in text or matches related images.
3. **Nudging Vectors:** Incorrect predictions trigger gradient updates that push related concepts closer together and unrelated ones apart.
4. **Scale:** Repeating this billions of times forms an organized semantic map.

---

## Why Embeddings Capture Human Bias

Because models learn from human-generated data, they reflect historical patterns and statistical stereotypes:
- **Historical Data:** If "doctor" appears disproportionately next to male pronouns in training text, the vector space reflects that skew.
- **No Moral Filter:** The objective is statistical prediction, not ethical fairness.
- **Mitigation:** Engineers use **data balancing** and **subspace debiasing** (mathematical adjustments to shift neutral concepts away from biased axes).

---

## Vector Normalisation & Similarity Metrics

Normalising vectors forces their length to 1, mapping all points onto a unit hypersphere.

### Formulas & Mechanics
- **Cosine Similarity:** Measures the angle between vectors \(A\) and \(B\):
  $$\text{Cosine similarity} = \frac{A \cdot B}{\|A\| \times \|B\|}$$
- **Dot Product:** Multiplies matching coordinates and sums them:
  $$A \cdot B$$
- **L2 (Euclidean) Distance:** Measures straight-line distance between tips:
  $$\text{L2 distance}^2 = 2 - 2(A \cdot B) \quad (\text{for unit vectors})$$

When vectors are normalised ($\|A\| = 1$, $\|B\| = 1$), the denominator disappears:
$$\text{Cosine similarity} = A \cdot B$$
This allows vector databases to use the faster dot product while preserving cosine similarity rankings.

---

## Quick Reference: When to Use Which Metric

| Metric | Measures | Best Used When... |
| :--- | :--- | :--- |
| **Cosine** | Angle (ignores length) | Document lengths vary; only semantic meaning matters. |
| **Dot Product** | Angle + Length | Length carries signal (e.g., popularity, frequency, confidence). |
| **L2 Distance** | Spatial closeness | Exact spatial clustering matters (e.g., facial recognition). |