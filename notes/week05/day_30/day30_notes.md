# Day 30: Choosing an Embedding Model

**Objective:** Learn how to select embedding models by balancing benchmark performance (MTEB), operational costs, dimensions, context lengths, and infrastructure limits. Budget **75 minutes**.

---

## Study Plan & Tasks

### 1. MTEB Leaderboard Navigation (20 Minutes)
*   **Task:** Browse the [MTEB Embedding Leaderboard](https://huggingface.co/spaces/mteb/leaderboard).
*   **Focus:** Filter by **Retrieval** task, model size, and license to identify models you can run locally on your Mac.

### 2. Model Documentation Reading (20 Minutes)
*   **Task:** Read the [Amazon Titan Text Embeddings Docs](https://docs.aws.amazon.com/bedrock/latest/userguide/titan-embedding-models.html).
*   **Focus:** Pay attention to native dimensions, token limits, and vector normalisation.


1. Insights from Your Open Amazon Titan Docs

When comparing Amazon Titan Text Embeddings V2 (amazon.titan-embed-text-v2:0) against the models in your study table, keep these architectural details in mind:
• Flexible Dimensions (Matryoshka-style): Like nomic-embed-text-v1.5, Titan V2 outputs 1,024 dimensions by default, but allows you to step down to 512 or 256 to cut vector database storage costs.
• Normalization by Default: Titan V2 automatically normalizes its output vectors to unit length (length = 1). As covered earlier, this means you can use Dot Product in your vector database for faster retrieval while getting exact Cosine Similarity rankings.
• Throughput vs. Latency: Notice that Bedrock throttles embedding models by Requests Per Minute (RPM) rather than tokens. If you test Titan V2 on a large corpus, batching documents or using throughput-optimized batch inference avoids hitting RPM bottlenecks

### 3. Practical Comparison & Overlap Analysis (35 Minutes)
*   **Task:** Embed a document corpus using two different models and compute **Overlap@5** across queries.
*   **Implementation:** Compare a local open-source model (e.g., `all-MiniLM-L6-v2`) against a larger open model or an API-based model (e.g., OpenAI `text-embedding-3-small`) to evaluate performance differences and compute exact API cost figures.

---

## Model Comparison Table

| Model | Dimensions | Cost per 1K Docs (approx.) | MTEB Retrieval / Score | Context Length | Key Trade-offs |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`all-MiniLM-L6-v2`** | 384 | Free (Self-hosted) | ~42 (Lower tier) | 256 tokens | Extremely fast and lightweight; weak on long texts and complex domains. |
| **`nomic-embed-text-v1.5`** | 768 (Matryoshka: down to 64) | Free (Self-hosted) | ~62.3 | 8,192 tokens | Open-source, long context, excellent performance-to-size ratio. Requires prompt prefixes (`search_query:` / `search_document:`). |
| **`text-embedding-3-small`** | 1,536 (flexible) | ~$0.00002 / doc ($0.02 / 1M tokens) | ~62.3 | 8,192 tokens | Cost-effective API model, fast, strong general performance. |
| **`text-embedding-3-large`** | 3,072 (flexible) | ~$0.00013 / doc ($0.13 / 1M tokens) | ~64.6 | 8,192 tokens | Top-tier quality, but higher API cost and larger storage footprint. |

> *Note: **Overlap@5** measures how many of the top 5 retrieved neighbours two models agree on, or how frequently relevant documents appear in the top 5 results.*

---

## Key Takeaways from Model Cards & Benchmarks

1. **MTEB Leaderboard Dynamics:** Always filter benchmarks by your specific task category (**Retrieval** vs. **Clustering** vs. **Classification**) and domain. General scores do not guarantee success in specialized domains like legal, medical, or code.
2. **Reading a Model Card (`nomic-embed-text-v1.5`):**
   * **Dimensions & Matryoshka Learning:** Supports truncating vectors down to smaller dimensions (e.g., 512, 256, 128) to save storage and memory with minimal performance drop.
   * **Context Window:** Supports up to 8,192 tokens, eliminating the rigid 256/512 token limits of older legacy models.
   * **Prefix Requirement:** Requires explicit task prefixes during encoding to optimize performance for asymmetric retrieval tasks.

---

## Check Yourself: Core Concept

> **Question:** For your corpus, what matters more: embedding quality, or how you chunk the text?

**Answer:** 
While a high-performing model improves semantic matching, **how you chunk the text is usually more critical to retrieval success**. 
* If your chunking strategy splits sentences mid-thought, isolates context from necessary definitions, or exceeds the model's optimal window, no embedding model can retrieve what isn't properly captured. 
* Effective chunking paired with a solid mid-tier model almost always outperforms a state-of-the-art model applied to poorly segmented text.