# Day 43 lab log: retrieval metrics (recall@k, MRR, nDCG)

**Date:** Mon 7 Dec 2026 · 75 min  
**Topic:** Retrieval metrics for the dense retriever: recall@k, MRR and nDCG  
**Deliverable:** `eval/retrieval_eval.py` printing recall@5, recall@10 and MRR  
**Code:** `eval/retrieval_eval.py` + `eval/queries.json`  
**Syllabus refs:** [DataTalksClub LLM Zoomcamp](https://github.com/DataTalksClub/llm-zoomcamp) retrieval evaluation module; start from Day 34 eval, but keep today's labelled set and metrics under `eval/`  
**Depends on:** Day 34 search API and core docs (`src/vectors_search/eval_recall.py`) · FastAPI on port 8000

**Scope note:** The syllabus asks for a 50-query labelled set. This log used the Day 34 20-query set (`core_1`…`core_20`) so the live scorecard could run against the existing index. Expanding to 50 queries from the real corpus is still open.

---

## Task status

- [x] Scorecard script at `eval/retrieval_eval.py` (recall@5, recall@10, MRR; nDCG via `--all-metrics`)
- [x] Eval set `eval/queries.json` with 20 queries mapped to `core_1`…`core_20`
- [x] `--seed` posts `{"docs": [...]}` to `/ingest` (fixes the bare-list 422 from Day 34)
- [x] Stub run (`--stub`) for offline smoke test
- [x] Live run against `http://localhost:8000/search` after seeding 20 core docs
- [x] Harder run with `--seed --with-distractors` (300 docs: 20 core + 280 distractors)
- [ ] Expand labelled set to 50 query → relevant chunk id pairs from the real corpus

---

## Experiment setup

- **Retriever:** Dense HNSW via FastAPI `POST /search` (`all-MiniLM-L6-v2`, normalised vectors)
- **Eval set:** 20 queries, one relevant `doc_id` each (so recall@k is binary: was the target in the top k?)
- **Seed A:** 20 core documents from `CORE_DOCS` in `eval_recall.py`
- **Seed B:** 20 core + 280 distractors (300 rows total)
- **Runtime:** Uvicorn on port 8000; Postgres 17 + `pgvector` on port 5433

---

## Layout

```text
eval/
  retrieval_eval.py
  queries.json
src/vectors_search/
  search_api.py
  eval_recall.py          # CORE_DOCS + EVAL_QUERIES source; ingest body fixed to {"docs": [...]}
```

---

## Results (observed 7 Dec 2026)

### Stub run (2 sample queries)

```text
python eval/retrieval_eval.py --stub
--- Dense retriever evaluation (2 queries) ---
recall@5  : 1.0000
recall@10 : 1.0000
MRR       : 0.6667
```

### Live run: core only (20 docs, 20 queries)

```text
python eval/retrieval_eval.py --seed
python eval/retrieval_eval.py
--- Dense retriever evaluation (20 queries) ---
recall@5  : 1.0000
recall@10 : 1.0000
MRR       : 0.9750
```

A second live run without re-seeding reproduced the same scores.

### Live run: core + distractors (300 docs, 20 queries)

```text
python eval/retrieval_eval.py --seed --with-distractors
python eval/retrieval_eval.py --all-metrics
Seeded 300 documents into the search index.
--- Dense retriever evaluation (20 queries) ---
recall@5  : 0.9500
recall@10 : 0.9500
MRR       : 0.9250
nDCG@10   : 0.9315
```

| Mode | Queries | Docs in index | Mean Recall@5 | Mean Recall@10 | Mean MRR | nDCG@10 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Stub (offline) | 2 | mock | 1.000 | 1.000 | 0.667 | — |
| Live dense (core only) | 20 | 20 | 1.000 | 1.000 | 0.975 | — |
| Live dense (core + 280 distractors) | 20 | 300 | 0.950 | 0.950 | 0.925 | 0.932 |

---

## Observation and breakdown

- **One relevant id → binary recall.** With a single `relevant_ids` entry per query, Recall@k is just "was the target in the top k?". Perfect recall@5 means every target landed in the top 5; recall@10 cannot be lower once that is true.
- **Core-only MRR 0.975.** Equivalent to 19 queries with the target at rank 1 and one at rank 2: `(19 × 1 + 1 × 0.5) / 20 = 0.975`. Ranking slip, not a miss from the top 5.
- **Distractors drop the score for real.** At 300 rows, recall@5 falls from 1.000 to 0.950 (1 of 20 targets missing from the top 5 and also from the top 10, since recall@10 matches). MRR falls to 0.925: the misses and lower ranks both hurt. nDCG@10 at 0.9315 sits between them, as expected when relevance is binary and mostly top-ranked.
- **Same recall@5 and recall@10 with distractors.** The one failed query was outside the top 10, not stuck between ranks 6 and 10. Raising k alone would not have recovered it on this run.
- **Stub MRR 0.6667 is by design.** The mock ranks one target first (`1/1`) and the other third (`1/3`); the mean is `2/3`. Useful for wiring checks, not for model quality.
- **Ingest contract.** Seeding must send `{"docs": [...]}`. A bare list 422s against the current `IngestRequest` (fixed in `eval_recall.py` and in `--seed`).

---

## Self-check

**Why is recall@k the first retrieval metric to watch for RAG?**

If the relevant chunks never make the top-k, the generator cannot use them. Precision and nDCG only matter once recall is in a usable range.

---

## Commands

```bash
# Offline smoke test
python eval/retrieval_eval.py --stub

# Seed core docs, then grade the live dense retriever
python eval/retrieval_eval.py --seed
python eval/retrieval_eval.py

# Harder eval (core + 280 distractors)
python eval/retrieval_eval.py --seed --with-distractors
python eval/retrieval_eval.py --all-metrics
