# Day 44 lab log: BM25 and hybrid search

**Topic:** BM25 (lexical search), hybrid retrieval and Reciprocal Rank Fusion (RRF)  
**Deliverable:** `eval/lexical_search.py` + `eval/retrieval_eval.py --backend {bm25,hybrid}`  
**Theory:** see [`day44.md`](day44.md)  
**Depends on:** Day 43 scorecard (`eval/retrieval_eval.py`, `eval/queries.json`) · Day 34 core docs (`src/vectors_search/eval_recall.py`) · FastAPI on port 8000 for dense/hybrid

---

## Task status

- [x] BM25 backend via `bm25s` (`--backend bm25`)
- [x] Hybrid dense + BM25 fused with RRF (`--backend hybrid`)
- [x] Distractor runs on a 300-doc corpus (20 core + 280 distractors)
- [x] Compared dense vs BM25 vs hybrid on the Day 43 20-query set
- [x] Diagnosed the dense miss (`core_10`, asymmetric-search query)
- [ ] Tune `rrf_k` (try 20 instead of 60) if rank-1 MRR matters

---

## Experiment setup

- **Backends:** `dense` (HTTP `POST /search`), `bm25` (in-process `bm25s`), `hybrid` (dense over HTTP + BM25, fused with RRF)
- **Eval set:** 20 queries from `eval/queries.json`, one relevant `doc_id` each
- **Corpus A:** 20 core docs only
- **Corpus B:** 20 core + 280 distractors (300 rows); distractors are generic software-engineering text
- **Runtime:** Uvicorn on port 8000 for dense/hybrid; BM25 needs no server

---

## Layout

```text
eval/
  lexical_search.py       # BM25Retriever, make_bm25_fn, make_hybrid_retriever (RRF)
  retrieval_eval.py       # --backend dense|bm25|hybrid
  queries.json
src/vectors_search/
  eval_recall.py          # CORE_DOCS + generate_distractors
  search_api.py
```

---

## Results (observed 8 Dec 2026)

### Stub (offline wiring check)

```text
python eval/retrieval_eval.py --stub
--- Retriever evaluation (stub, 2 queries) ---
recall@5  : 1.0000
recall@10 : 1.0000
MRR       : 0.6667
```

### Dense (after seed; scores match the 300-doc distractor regime)

```text
python eval/retrieval_eval.py --seed
python eval/retrieval_eval.py
--- Retriever evaluation (dense, 20 queries) ---
recall@5  : 0.9500
recall@10 : 0.9500
MRR       : 0.9250
```

Note: a later `--seed` without distractors printed "Seeded 20 documents" but still reported 0.950 / 0.950 / 0.925. Upsert does not wipe prior distractors, so the HTTP index may still have held the 300-doc set from an earlier `--seed --with-distractors`.

### BM25 alone (300-doc corpus, no server)

```text
python eval/retrieval_eval.py --backend bm25 --with-distractors
--- Retriever evaluation (bm25, 20 queries) ---
recall@5  : 1.0000
recall@10 : 1.0000
MRR       : 1.0000
```

### Summary: dense vs BM25 vs hybrid (300 docs, 20 queries)

| Retriever | Corpus | recall@5 | recall@10 | MRR |
| --- | --- | --- | --- | --- |
| Dense | 300 docs | 0.950 | 0.950 | 0.925 |
| Hybrid (RRF) | 300 docs | 1.000 | 1.000 | 0.950 |
| BM25 | 300 docs | 1.000 | 1.000 | 1.000 |

### Dense miss recovered by hybrid

```text
MISS: Asymmetric search matching queries to document passages
   -> distractor_270, distractor_260, distractor_155, distractor_185, distractor_275
```

Target: `core_10`. Dense returned five distractors and no relevant id. BM25 hits because the relevant doc carries distinctive tokens. Hybrid inherits that hit and lifts recall from 0.95 to 1.0.

---

## Observation and breakdown

- **Hybrid is the safety net.** Dense missed 1 of 20 targets; hybrid recovered it (recall 0.95 → 1.0). That is the Day 44 story on a real query.
- **MRR 0.925 → 0.950, not 1.0.** Fusion found the doc but did not put it at rank 1. RRF rewards consensus: a document only BM25 ranked highly can sit below a distractor that both backends placed mid-list. Correct RRF behaviour, not a bug. Lower `rrf_k` (for example 20) would sharpen the advantage of being #1 in either list.
- **BM25 at 1.0 is expected on this set.** Many eval queries share distinctive tokens with their docs (`eu-north-1`, `HNSW`, `ERR-9042`, "Asymmetric search"). That shows a keyword-friendly labelled set, not that BM25 beats dense in general. Dense at 0.95 against the same set is the stronger semantic result.
- **Distractors rarely compete.** Samples are generic Python / software-engineering prose, while queries are AWS / vector-DB specific, so dense recall stayed high. A harder future benchmark would place distractors in the same topic neighbourhood as the queries.
- **Recall win matters more than MRR for top-5 RAG.** Moving from "miss entirely" to "found, maybe not at #1" is what feeds the generator.

---

## Commands

```bash
# BM25 alone (no server)
python eval/retrieval_eval.py --backend bm25 --with-distractors

# Dense + BM25 hybrid (seed the HTTP dense side first)
python eval/retrieval_eval.py --seed --with-distractors
python eval/retrieval_eval.py --backend hybrid --with-distractors
```
