# Day 46 lab log: query rewriting and Bedrock Knowledge Bases

**Date:** Thu 10 Dec 2026 · 75 min
**Topic:** Managed retrieval via Bedrock Knowledge Bases (S3 Vectors) and pre-retrieval LLM query rewriting
**Deliverable:** Comparison metrics for `Bedrock KB (Retrieve)` and `LLM-rewritten worst-10 queries` (`Recall@5`, `Recall@10`, `MRR`, `nDCG@10`, `p50`/`p95` latency) + setup cost and teardown verification
**Code:** `eval/retrieval_eval.py` · `eval/bedrock_kb_retriever.py` · `eval/query_rewriter.py` · `eval/queries.json`
**Depends on:** Day 43 retrieval metrics · Day 44 `bm25s` + RRF hybrid · Day 45 reranker & latency harness

---

## Schedule & task status

- [ ] **00–20 min (Read):** Review [Bedrock Knowledge Bases docs](https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base.html), the [Retrieve API guide](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_Retrieve.html), and [S3 Vectors docs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors.html)
- [ ] **20–60 min (Build & benchmark):** Build a Knowledge Base over **100 docs** backed by **S3 Vectors**, run all **50** `eval/queries.json` queries through `Retrieve`, and score with `eval/retrieval_eval.py`
- [ ] **60–75 min (Query rewriting):** Have an LLM rewrite the **10 worst-performing queries**, rerun those 10, and log the before/after delta
- [ ] **Teardown (same day):** Delete the Knowledge Base, S3 Vectors index/bucket, and staging S3 bucket before the Day 47 rest day

---

## Concepts & trade-offs

### 1. Bedrock Knowledge Bases + S3 Vectors

- **Managed vs. custom setups:** Managed setups handle parsing, chunking, embeddings, hybrid search, and default reranking via `managedSearchConfiguration`. Connecting your own vector store (such as **S3 Vectors**, OpenSearch Serverless, or Aurora) gives control over chunking and parsing via `vectorSearchConfiguration`.
- **Check yourself — managed convenience vs. lost control:**
  - *Managed for you:* ingestion pipeline, document parsing, embedding generation, hybrid/vector indexing, built-in reranking, IAM/metadata filtering.
  - *Control you lose:* custom chunk-boundary rules beyond preset strategies, low-level index tuning (`ef_search`, `M`, BM25 parameters), semantic-only search on fully managed setups, and sub-20 ms local latency (API network hops).

### 2. Pre-retrieval query rewriting (10 worst queries)

- **Contextualization:** resolves ambiguous pronouns or implicit references before retrieval.
- **Multi-query expansion:** generates 2–3 paraphrases and merges ranked lists via Reciprocal Rank Fusion (`k = 60`).
- **HyDE (Hypothetical Document Embeddings):** generates a short hypothetical answer passage so the query embedding matches document style.

---

## Results (observed 10 Dec 2026)

- **Dense (`pgvector`, baseline):** 50 queries · 100 docs · Recall@5 `—` · Recall@10 `—` · MRR `—` · nDCG@10 `—` · p50 `—` · p95 `—`
- **Hybrid (`bm25s` + RRF, baseline):** 50 queries · 100 docs · Recall@5 `—` · Recall@10 `—` · MRR `—` · nDCG@10 `—` · p50 `—` · p95 `—`
- **Hybrid + Reranker (Day 45 baseline):** 50 queries · 100 docs · Recall@5 `—` · Recall@10 `—` · MRR `—` · nDCG@10 `—` · p50 `—` · p95 `—`
- **Bedrock Knowledge Base (`Retrieve`):** 50 queries · 100 docs · Recall@5 `X.XXXX` · Recall@10 `X.XXXX` · MRR `X.XXXX` · nDCG@10 `X.XXXX` · p50 `XX.X ms` · p95 `XX.X ms`
- **Worst-10 queries (raw baseline):** 10 queries · 100 docs · Recall@5 `X.XXXX` · Recall@10 `X.XXXX` · MRR `X.XXXX` · nDCG@10 `X.XXXX` · p50 `XX.X ms` · p95 `XX.X ms`
- **Worst-10 queries (LLM rewritten):** 10 queries · 100 docs · Recall@5 `X.XXXX` · Recall@10 `X.XXXX` · MRR `X.XXXX` · nDCG@10 `X.XXXX` · p50 `XX.X ms` · p95 `XX.X ms`

---

## Cost log & AWS resource teardown

### Setup & run cost (100 docs, 60 `Retrieve` calls)

- **Vector store — S3 Vectors:** pay-per-use storage and query pricing with zero idle hourly compute minimums (**< $0.05** total for the lab). *Avoided OpenSearch Serverless, which bills a minimum compute floor every hour it exists.*
- **Embedding ingestion (`Titan Text Embeddings V2`):** **< $0.01** for 100 documents.
- **Bedrock `Retrieve` API:** $1.00 per 1,000 queries → **< $0.01** for 60 evaluation calls.
- **Estimated total lab spend:** **< $0.07** (actual billed: `$X.XX`).

### Teardown checklist (complete before the Day 47 rest day)

- [ ] Delete Bedrock Knowledge Base (`aws bedrock-agent delete-knowledge-base --knowledge-base-id <KB_ID>`)
- [ ] Delete S3 Vectors index and vector bucket (`aws s3vectors delete-index ...` / `aws s3vectors delete-vector-bucket ...`)
- [ ] Empty and delete staging S3 source bucket (`aws s3 rb s3://<STAGING_BUCKET> --force`)
- [ ] Confirm in the AWS Console that zero Knowledge Bases, vector buckets, or OpenSearch collections remain active

---

## Observations & check-yourself notes

- **What Bedrock KB managed vs. what control was lost:** *(fill in after running — e.g. zero infrastructure setup with S3 Vectors, but less control over chunk splits and hybrid weighting than `pgvector` + `bm25s`.)*
- **Latency & quality vs. self-hosted stack:** *(fill in after running — compare `Retrieve` API round-trip `p50`/`p95` and `MRR` against the Day 45 reranker results.)*
- **Impact of LLM query rewriting on worst-10 queries:** *(fill in after running — note which of the 10 failure cases improved in rank and whether the added LLM latency is justified.)*

---

## Commands

```bash
# One-time: seed the local HTTP index (dense baseline) with 100 docs
python eval/retrieval_eval.py --seed

# Local baselines (same eval set, same corpus)
python eval/retrieval_eval.py --backend dense  --all-metrics
python eval/retrieval_eval.py --backend hybrid --all-metrics

# Bedrock Knowledge Base over S3 Vectors
python eval/retrieval_eval.py --backend bedrock-kb --kb-id <KB_ID> --all-metrics

# Worst-10 raw vs. LLM-rewritten
python eval/retrieval_eval.py --backend bedrock-kb --kb-id <KB_ID> --worst-k 10 --all-metrics
python eval/retrieval_eval.py --backend bedrock-kb --kb-id <KB_ID> --worst-k 10 --rewrite --all-metrics

# Teardown AWS resources
aws bedrock-agent delete-knowledge-base --knowledge-base-id <KB_ID>
aws s3vectors delete-index --vector-bucket-name <VECTOR_BUCKET> --index-name <INDEX_NAME>
aws s3vectors delete-vector-bucket --vector-bucket-name <VECTOR_BUCKET>
aws s3 rb s3://<STAGING_BUCKET> --force