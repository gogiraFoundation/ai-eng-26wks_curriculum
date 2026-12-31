Here is a cleaned-up, structured rewrite of your Day 49 lab log (`49_days.md`), keeping your schedule, release checklist, summary table, exam prompts, and billing verification intact while tightening formatting and adding concise reference solutions so you can self-grade cleanly.

```markdown
# Day 49 Lab Log: Ship, Phase Review & Exam Hour

- **Date:** Sun 13 Dec 2026 · 90 min
- **Topic:** Retrieval module wrap-up, `retrieval-v1.0` release tag, self-exam, and AWS billing verification
- **Deliverables:** Annotated `retrieval-v1.0` git tag · Consolidated retrieval comparison summary · Self-exam answers & rubric · Zero-spend AWS billing check
- **Dependencies:** Day 43 retrieval metrics · Day 44 `bm25s` + RRF hybrid · Day 45 reranker & latency harness · Day 46 query rewriting & Bedrock KB

---

## Schedule & Task Status

- [ ] **00–20 min (Ship & Tag):** Clean up `eval/` scripts, verify `README.md` and lab logs are complete, merge final PR, and tag `retrieval-v1.0`
- [ ] **20–40 min (Phase Review):** Consolidate Day 43–46 metrics into a single decision summary covering dense, hybrid, reranking, query rewriting, and Bedrock KB
- [ ] **40–85 min (Exam Hour):** Complete closed-book retrieval architecture and trade-off questions
- [ ] **85–90 min (Billing Check):** Verify in AWS Billing & Cost Management that Day 46 Bedrock KB and S3 Vectors / index resources have zero lingering charges

---

## Ship Checklist (`retrieval-v1.0`)

- [ ] All Day 43–46 lab logs committed and merged into `main`
- [ ] Evaluation harness runs cleanly (`python eval/retrieval_eval.py --help`)
- [ ] Created and pushed annotated release tag:
  ```bash
  git checkout main && git pull
  git tag -a retrieval-v1.0 -m "Release retrieval-v1.0: dense, BM25/RRF hybrid, reranker, query rewriting, and Bedrock KB benchmarks"
  git push origin retrieval-v1.0

```

---

## Consolidated Retrieval Summary (Days 43–46)

> Fill in measured values from your Day 43–46 evaluation runs before tagging `retrieval-v1.0`.

| Approach | Recall@5 | Recall@10 | MRR | nDCG@10 | p50 Latency | p95 Latency | Best Use Case |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Dense (`pgvector`) | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` | Fast semantic baseline & paraphrases |
| Sparse (`bm25s`) | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` | Exact IDs, codes, rare terms |
| Hybrid (RRF) | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` | General-purpose production default |
| Hybrid + Reranker | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` | High-precision top-k ordering |
| Query Rewriting | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` | Ambiguous, multi-hop, or underspecified queries |
| Bedrock KB (`Retrieve`) | `X.XXXX` | `X.XXXX` | `X.XXXX` | `X.XXXX` | `XX.X ms` | `XX.X ms` | Managed ingestion & rapid prototyping |

---

## Exam Hour (Closed-Book Check)

1. **Metrics:** When would `Recall@10` stay flat while `MRR` and `nDCG@10` jump significantly?
2. **Fusion:** Why does Reciprocal Rank Fusion (`1 / (k + rank)`) work without normalizing raw cosine similarity and BM25 scores?
3. **Reranking:** Why run a cross-encoder reranker on the top 20–50 candidates rather than across the full corpus?
4. **Query Rewriting:** When does HyDE hurt retrieval quality compared to raw query embedding?
5. **Managed vs. Self-Hosted:** What operational overhead does Amazon Bedrock Knowledge Bases remove, and what retrieval knobs do you give up?

### My Answers (Write Before Checking Rubric)

* **Q1:** *(Your answer)*
* **Q2:** *(Your answer)*
* **Q3:** *(Your answer)*
* **Q4:** *(Your answer)*
* **Q5:** *(Your answer)*

### Reference Key & Self-Grade

* **Q1 (`Recall@10` flat, `MRR` / `nDCG@10` up):** The relevant documents were already inside the top 10 before the change, so whether a hit appears in the top 10 didn't change—but ranking improvements moved the first relevant doc closer to rank 1 (raising `MRR`) and placed more relevant docs higher in ranks 1–10 (raising `nDCG@10`). · **Score:** `_ / 1`
* **Q2 (RRF without score normalization):** RRF uses **ordinal rank** (`1, 2, 3, ...`) rather than raw model scores, which have incompatible scales, distributions, and unbounded upper ranges across BM25 and dense cosine/dot-product spaces. Using `1 / (k + rank)` makes contributions comparable and dampens extreme rank-1 spikes via `k`. · **Score:** `_ / 1`
* **Q3 (Cross-encoder on top 20–50 vs. full corpus):** Cross-encoders attend jointly over `(query, document)` pairs rather than precomputing independent embeddings, so scoring every document in a large corpus scales linearly with corpus size and latency becomes prohibitive. A fast first-stage retriever narrows the set to high-recall candidates first. · **Score:** `_ / 1`
* **Q4 (When HyDE hurts vs. raw query):** When the generator hallucinates plausible-sounding but factually wrong or off-target details (especially on exact IDs, niche domain facts, or strict constraints), or when the query is already short and specific so the hypothetical answer adds noise and semantic drift. · **Score:** `_ / 1`
* **Q5 (Bedrock KB trade-offs):** Removes data-source ingestion pipelines, chunking/embedding orchestration, and vector index hosting/scaling overhead. Gives up low-level control over custom hybrid fusion weights/scoring formulas, bespoke tokenizer/BM25 rules, custom pre/post-processing hooks, and fine-grained index/model internals. · **Score:** `_ / 1`
* **Total Self-Grade:** `_ / 5`

---

## AWS Billing Check (13 Dec 2026)

* **Month-to-date AWS spend:** `$X.XX`
* **Amazon Bedrock usage:** `$X.XX` (confirm zero ongoing charges after Day 46 teardown)
* **Amazon S3 / S3 Vectors / OpenSearch:** `$X.XX` (confirm zero active vector buckets, indexes, or OCUs)
* **Status:** `[ ] Verified clean — no active paid resources`

