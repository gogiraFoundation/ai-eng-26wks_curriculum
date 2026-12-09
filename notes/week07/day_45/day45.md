# Day 45 lab log: cross-encoder reranking and latency (p50/p95)

**Date:** Wed 9 Dec 2026 · 75 min
**Topic:** Two-stage retrieval with cross-encoder reranking and latency profiling (p50/p95)
**Deliverable:** Table row for `+rerank` with `recall@5`, `recall@10`, `MRR`, `nDCG@10`, and end-to-end latency (`p50` / `p95`)
**Code:** `eval/retrieval_eval.py` · `eval/reranker.py` · `eval/queries.json`
**Depends on:** Day 34 search API (`POST /search`) · Day 43 retrieval metrics · Day 44 `bm25s` + RRF hybrid

**Headline:** Reranking has **no quality headroom** on this saturated 20-query benchmark. All four dense/hybrid × ±rerank configurations converge on the same ranking scores (`recall@5/10 = 1.0000`, `MRR = 0.9750`, `nDCG@10 = 0.9815`), so latency — not accuracy — decides the winner.

---

## Task status

- [x] Cross-encoder reranker (`eval/reranker.py`, `cross-encoder/ms-marco-MiniLM-L-6-v2`)
- [x] Per-query wall-clock latency (`p50` / `p95` ms via `time.perf_counter()`)
- [x] `--rerank` and `--candidate-pool` wired into `eval/retrieval_eval.py`
- [x] Full 2×2 benchmark (dense / hybrid × no-rerank / rerank) over 300 docs
- [x] Bedrock reranker cost check for 10k queries/day
- [ ] Diagnose the single rank-2 query (stage-1 miss vs cross-encoder miss)
- [ ] Paraphrase-heavy eval set so rerank has headroom to show a quality delta

---

## Experiment setup

- **Scope:** 20 queries (`eval/queries.json`) against 300 documents (20 core + 280 distractors). Compared with Day 43 dense and Day 44 hybrid on the same seed.
- **Stage 1 (retriever):** dense HNSW (`all-MiniLM-L6-v2` via FastAPI `POST /search`) **or** hybrid RRF (`k = 60`) merging dense + in-process `bm25s`. Candidate pool `N = 20` (`--candidate-pool 20`).
- **Stage 2 (reranker):** Cross-encoder (`cross-encoder/ms-marco-MiniLM-L6-v2`) scores `(query, doc_text)` pairs and re-sorts candidates to `top_k = 10`.
- **Latency:** Wall-clock `time.perf_counter()` per query; p50 / p95 across the 20-query set. One warm-up call before timing when `--rerank` is set, so model load is excluded.
- **Seed consistency:** All rows below come from a single `--seed --with-distractors` index build (300 docs). HNSW is approximate: re-ingesting shifts graph edges and can change top-5 membership between builds, so numbers are only comparable within one seed. That is why Day 44 dense showed 0.95 and this build shows 1.0 — do not attribute that jump to reranking.

---

## Results (observed 9 Dec 2026)

All rows from a single `--seed --with-distractors` build (300 docs, 20 queries):

| Retriever | Command | Recall@5 | Recall@10 | MRR | nDCG@10 | p50 | p95 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Dense (`pgvector`) | `--seed --with-distractors` (default dense) | 1.0000 | 1.0000 | 0.9750 | 0.9815¹ | 14.8 ms | 26.0 ms |
| Hybrid (RRF) | `--backend hybrid --with-distractors --all-metrics` | 1.0000 | 1.0000 | 0.9750 | 0.9815 | 15.6 ms | 46.3 ms |
| Dense + Rerank | `--backend dense --rerank --with-distractors --seed --all-metrics` | 1.0000 | 1.0000 | 0.9750 | 0.9815 | 34.4 ms | 42.1 ms |
| **Hybrid + Rerank** | `--backend hybrid --rerank --with-distractors --all-metrics` | **1.0000** | **1.0000** | **0.9750** | **0.9815** | **48.6 ms** | **186.1 ms** |
| BM25 (`bm25s`) — Day 44 ref | `--backend bm25 --with-distractors --all-metrics` | 1.0000 | 1.0000 | 1.0000 | 1.0000 | — | — |

¹ Dense baseline was first measured without `--all-metrics`, so nDCG@10 printed as `—`. With identical MRR 0.9750 and one relevant doc per query, nDCG@10 is 0.9815 by construction; re-running with `--all-metrics` fills the cell.

**Bold row** is the syllabus `+rerank` deliverable. The other rows are context so that one row is interpretable.

> **Latency caveat:** at `n = 20`, p95 ≈ max. Hybrid+rerank p95 of 186.1 ms is a single outlier (~3.8× its own p50); treat it as an upper bound, not a stable percentile. Prefer p50 for comparison. Repeat runs on the same seed showed p50/p95 jitter (hybrid: 13.7/61.9 vs 15.6/46.3 ms) while quality metrics stayed flat — the latency numbers are directional, not precise.

---

## Key findings

**1. Reranking produced zero quality gain on this benchmark.**
Dense, hybrid, dense+rerank and hybrid+rerank share the same quality vector: recall@5/10 = 1.0000, MRR = 0.9750, nDCG@10 = 0.9815. The cross-encoder did not promote the one rank-2 query, and there were no other misses to fix. The benchmark is saturated: 19/20 queries already sit at rank 1 after stage 1, which fixes nDCG@10 at `(19 × 1.0 + 1 × 0.6309) / 20 = 0.9815` regardless of reranking.

**2. Reranking costs 2.2–3.5× median latency for that zero gain.**
Dense p50 14.8 → 34.4 ms; hybrid p50 15.6 → 48.6 ms. This is the expected two-stage trade (N cross-encoder forward passes), but on this set there is nothing to buy with that cost.

**3. When a reranker is present, the cheaper first stage wins.**
Dense+rerank (p50 34.4 ms, p95 42.1 ms) dominates hybrid+rerank (p50 48.6 ms, p95 186.1 ms) at identical quality. Once the cross-encoder does final ordering, stage 1 only needs the right doc in the candidate pool; dense does that as well as hybrid here, without paying for BM25 + RRF.

**4. BM25 alone scored 1.0000 on all metrics.**
Do not read this as "BM25 beats dense." Fourteen of twenty eval queries contain at least one distinctive token (`eu-north-1`, `HNSW`, `ERR-9042`, `Matryoshka`) that appears verbatim in the relevant doc. The eval set is keyword-friendly by construction. Dense reaching MRR 0.9750 on the same set (semantics, not strings) is arguably the stronger result.

---

## Why two-stage, and why only top-N

- **Why two-stage?** Bi-encoders encode query and doc independently, so they scale to millions of docs but cannot model token-level query–doc interaction. Cross-encoders attend jointly over `(query, doc)` and score more precisely, but cost is O(candidates), so they cannot scan the whole corpus.
- **Why only top-N?** Restricting the cross-encoder to `N = 20` keeps per-query latency in tens of milliseconds. Thousands of docs would push latency into seconds. Stage-1 recall@20 is therefore the ceiling on rerank quality: if the right doc is not in the pool, no reranker can surface it.

---

## Bedrock reranker cost check (10k queries/day)

- **Cohere Rerank 3.5 (Bedrock `Rerank` API):** $2.00 per 1,000 queries (up to 100 chunks/query, ≤ 500 tokens/chunk). At 10,000 queries/day reranking top-30 chunks, that is **$20.00/day ≈ $600.00/month** (300k queries).
- **Bedrock Managed Knowledge Base (built-in reranker):** no separate rerank fee, but **$1.00 per 1,000 Retrieve API calls** — **$10.00/day ≈ $300.00/month** at 10k QPD, plus $5/GB-month storage.
- **Takeaway:** On this corpus, paying **$600/month** (or +20–35 ms local p50) buys **zero MRR gain** over dense/hybrid stage-1 retrieval. The local cross-encoder is strictly cheaper than Bedrock Rerank here; whether either is worth it depends on a benchmark that has headroom (see Follow-up).

---

## Follow-up (not done today)

- **Find the rank-2 query.** One query keeps MRR at 0.9750 under every configuration. Diagnostic: is its relevant doc at rank 2 inside the top-20 pool (genuine cross-encoder miss), or absent from the pool (stage-1 recall problem)? The second case means widen `--candidate-pool`, not swap the reranker.
- **Build a paraphrase-heavy eval set.** Strip distinctive tokens and describe the concept instead. Expect BM25 to drop and dense to hold; that gives the reranker real headroom. The current set cannot demonstrate rerank's value.
- **Add multi-relevant-doc queries.** nDCG@10 earns its keep when there are 2+ relevant docs per query and position among hits matters. Single-relevant-doc grading makes nDCG binary-ish.

---

## Commands

```bash
# One-time: seed the HTTP index with core + 280 distractors
python eval/retrieval_eval.py --seed --with-distractors

# Baseline rows (no rerank)
python eval/retrieval_eval.py --backend dense  --with-distractors --seed --all-metrics
python eval/retrieval_eval.py --backend hybrid --with-distractors --all-metrics

# Reranked rows (+rerank with p50/p95 latency)
python eval/retrieval_eval.py --backend dense  --with-distractors --seed --rerank --all-metrics
python eval/retrieval_eval.py --backend hybrid --with-distractors --rerank --all-metrics

### NB
--seed on dense commands is a validator requirement when --with-distractors is set for --backend dense, not a functional need after the one-time seed. 
### It re-ingests 300 docs (~2 s) harmlessly. Do not treat a re-seed quality jump as a rerank win.