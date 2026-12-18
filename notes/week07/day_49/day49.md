# Day 49 lab log: Ship, phase review & exam hour
**Date:** Sun 13 Dec 2026 · 90 min  
**Topic:** Retrieval module wrap-up, `retrieval-v1.0` release tag, self-exam, and AWS billing verification  
**Deliverable:** Annotated `retrieval-v1.0` git tag · Consolidated retrieval comparison summary · Self-exam answers · Zero-spend AWS billing check  
**Depends on:** Day 43 retrieval metrics · Day 44 `bm25s` + RRF hybrid · Day 45 reranker & latency harness · Day 46 query rewriting & Bedrock KB

---

## Schedule & task status

- [ ] **00–20 min (Ship & Tag):** Clean up `eval/` scripts, verify `README.md` / lab logs are complete, merge final PR, and tag `retrieval-v1.0`
- [ ] **20–40 min (Phase Review):** Consolidate Day 43–46 metrics into a single decision summary (when to use dense, hybrid, reranking, query rewriting, or managed Bedrock KB)
- [ ] **40–85 min (Exam Hour):** Complete closed-book architecture & retrieval trade-off questions below
- [ ] **85–90 min (Billing Check):** Verify in AWS Billing & Cost Management that Day 46 Bedrock KB / S3 Vectors resources incurred no lingering charges

---

## Ship checklist (`retrieval-v1.0`)

- [ ] All Day 43–46 lab logs committed and up to date in `main`
- [ ] Evaluation harness reproducible (`python eval/retrieval_eval.py --help` runs cleanly)
- [ ] Created and pushed annotated release tag:
  ```bash
  git checkout main && git pull
  git tag -a retrieval-v1.0 -m "Release retrieval-v1.0: dense, BM25/RRF hybrid, reranker, query rewriting, and Bedrock KB benchmarks"
  git push origin retrieval-v1.0
  ```

---

## Consolidated retrieval summary (Days 43–46)

| Approach | Recall@5 | Recall@10 | MRR | nDCG@10 | p50 Latency | p95 Latency | Best Use Case |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Dense (`pgvector`) | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` | Fast semantic baseline |
| Sparse (`bm25s`) | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` | Exact IDs, error codes, rare terms |
| Hybrid (RRF) | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` | General-purpose production default |
| Hybrid + Reranker | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` | High-precision top-k ordering |
| Query Rewriting | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` | Ambiguous / multi-turn queries |
| Bedrock KB (`Retrieve`) | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` | Managed ingestion & rapid prototyping |

---

## Exam hour (closed-book check)

1. **Metrics:** When would `Recall@10` stay flat while `MRR` and `nDCG@10` jump significantly?
2. **Fusion:** Why does Reciprocal Rank Fusion (`1 / (k + rank)`) work without normalizing raw cosine similarity and BM25 scores?
3. **Reranking:** Why run a cross-encoder reranker on the top 20–50 candidates rather than across the full corpus?
4. **Query Rewriting:** When does HyDE hurt retrieval quality compared to raw query embedding?
5. **Managed vs. Self-Hosted:** What operational overhead does Amazon Bedrock Knowledge Bases remove, and what retrieval knobs do you give up?

### My answers & self-grade
- **Q1:** *(Write answer before checking notes)*
- **Q2:** *(Write answer before checking notes)*
- **Q3:** *(Write answer before checking notes)*
- **Q4:** *(Write answer before checking notes)*
- **Q5:** *(Write answer before checking notes)*

---

## AWS billing check (13 Dec 2026)

- **Month-to-date AWS spend:** `$X.XX`
- **Amazon Bedrock usage:** `$X.XX` (confirm zero ongoing charges after Day 46 teardown)
- **Amazon S3 / S3 Vectors / OpenSearch:** `$X.XX` (confirm zero active vector buckets, indexes, or OCUs)
- **Status:** `[ ] Verified clean — no active paid resources`
