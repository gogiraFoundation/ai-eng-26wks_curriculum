# Day 48 — Retriever Comparison (`reports/retriever-comparison.md`)

- **Date:** Saturday, 12 Dec
- **Corpus:** 403 docs (123 core docs + 280 distractors)
- **Evaluation set:** 104 queries across 13 categories
- **Shared interface:** `RetrieveFn` (`(query, top_k) -> list[str]`) with `BM25Retriever`, local dense (`all-MiniLM-L6-v2`), `BedrockKBRetriever` (mapped via `eval/export_core_docs.py --map-results`), and `make_hybrid_retriever` (RRF)
- **Chunking grid:**
  - *Chunking Strategy A:* `<fill in baseline chunking config, e.g., fixed-size / document-level>`
  - *Chunking Strategy B:* `<fill in second chunking config, e.g., section/recursive chunking>`
- **References:** [DataTalksClub LLM Zoomcamp](https://github.com/DataTalksClub/llm-zoomcamp) · [*Lost in the Middle*](https://arxiv.org/abs/2307.03172)

---

## Chosen Default & Biggest Improvement

- **Chosen Default:** **Hybrid** (RRF over dense + BM25; `w=1.0` gives `0.925` overall, matching `make_hybrid_retriever` with `0.000` delta, while `bm25_weight=2.0` reaches `0.951` in `weighted_rrf.py`). It leads overall `Recall@5` (`0.990`), `Recall@10` (`0.990`), `MRR` (`0.925`), and `nDCG@10` (`0.942`).
- **Biggest Single Improvement:** Moving from **dense-only** to **hybrid** on **`exact_id`** lookups:
  - `Recall@5`: `0.833` → `1.000`
  - `MRR`: `0.628` → `0.917`
  - `nDCG@10`: `0.718` → `0.938`
  - `failing_queries.py` failures drop from **18 / 35** (dense) to **11 / 35** (hybrid), and **6 / 35** (BM25).

---

## Comparison Grid (5 Retrievers × 2 Chunking Strategies)

> Replace `<pending>` once you finish running Chunking Strategy B and adding Bedrock KB via `eval/export_core_docs.py --map-results`.

### Strategy A — Overall Metrics (n = 104)

| Retriever | Recall@5 | Recall@10 | MRR | nDCG@10 | Failing / 35 | Notes |
|---|---:|---:|---:|---:|---:|---|
| **BM25** | 0.971 | 0.981 | 0.923 | 0.933 | 6 | Strong on exact IDs & near-dupes; `0.000` on `cross_lingual` |
| **Dense (`all-MiniLM-L6-v2`)** | 0.966 | 0.986 | 0.879 | 0.904 | 18 | Weakest on `exact_id` MRR (`0.628`) & `multi_hop` (`0.900` R@5) |
| **Hybrid (RRF, default)** | **0.990** | **0.990** | **0.925** | **0.942** | 11 | Best overall recall, MRR, and nDCG@10 |
| **Retriever 4** | `<pending>` | `<pending>` | `<pending>` | `<pending>` | `<pending>` | `<add 4th retriever name & config>` |
| **Bedrock KB** | `<pending>` | `<pending>` | `<pending>` | `<pending>` | `<pending>` | Via `eval/export_core_docs.py --map-results` |

### Strategy B — Overall Metrics (n = 104)

| Retriever | Recall@5 | Recall@10 | MRR | nDCG@10 | Failing / 35 | Notes |
|---|---:|---:|---:|---:|---:|---|
| **BM25** | `<pending>` | `<pending>` | `<pending>` | `<pending>` | `<pending>` | |
| **Dense (`all-MiniLM-L6-v2`)** | `<pending>` | `<pending>` | `<pending>` | `<pending>` | `<pending>` | |
| **Hybrid (RRF, default)** | `<pending>` | `<pending>` | `<pending>` | `<pending>` | `<pending>` | |
| **Retriever 4** | `<pending>` | `<pending>` | `<pending>` | `<pending>` | `<pending>` | |
| **Bedrock KB** | `<pending>` | `<pending>` | `<pending>` | `<pending>` | `<pending>` | |

### Strategy A — Per-Category Breakdown (BM25 / Dense / Hybrid)

| Category | n | BM25 R@5 / MRR | Dense R@5 / MRR | Hybrid R@5 / MRR | Hybrid nDCG@10 |
|---|---:|---|---|---|---:|
| `acronym` | 5 | 1.000 / 0.867 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 |
| `baseline` | 20 | 1.000 / 0.975 | 1.000 / 0.975 | 1.000 / 0.975 | 0.982 |
| `cross_lingual` | 2 | 0.000 / 0.000 | 0.500 / 0.125 | 0.500 / 0.100 | 0.193 |
| `domain_fact` | 9 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 |
| `exact_id` | 12 | 1.000 / 0.958 | 0.833 / 0.628 | 1.000 / 0.917 | 0.938 |
| `long_doc` | 3 | 1.000 / 0.750 | 1.000 / 0.778 | 1.000 / 1.000 | 1.000 |
| `multi_hop` | 5 | 1.000 / 1.000 | 0.900 / 0.767 | 1.000 / 0.800 | 0.847 |
| `multilingual` | 8 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 |
| `near_duplicate` | 8 | 1.000 / 1.000 | 1.000 / 0.750 | 1.000 / 1.000 | 0.908 |
| `negation` | 9 | 0.889 / 0.907 | 1.000 / 1.000 | 1.000 / 1.000 | 0.959 |
| `paraphrase` | 9 | 1.000 / 0.856 | 1.000 / 0.944 | 1.000 / 0.944 | 0.959 |
| `table_number` | 6 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 |
| `version_conflict` | 8 | 1.000 / 0.812 | 1.000 / 1.000? *(check: 0.812)* | 1.000 / 0.812 | 0.862 |

*(Note: `version_conflict` MRR is `0.812` across BM25, dense, and hybrid in the run output above.)*

### Weighted RRF Sweep (`eval/weighted_rrf.py`)

| BM25 Weight | Overall | `exact_id` | `near_duplicate` | `multi_hop` | `cross_lingual` | `paraphrase` | `negation` |
|---:|---:|---:|---:|---:|---:|---:|---:|
| `1.0` | 0.925 | 0.917 | 0.875 | 0.800 | 0.100 | 0.944 | 0.944 |
| `1.5` | 0.947 | 0.958 | 1.000 | 0.900 | 0.100 | 0.944 | 0.926 |
| `2.0` | **0.951** | **0.958** | **1.000** | **1.000** | 0.071 | **0.944** | 0.917 |
| `3.0` | 0.944 | 0.958 | 1.000 | 1.000 | 0.062 | 0.926 | 0.917 |

---

## Failure Analysis (10 Queries)

Six queries fail across all three retrievers (`#30`, `#59`, `#60`, `#62`, `#84`, `#85`); the remaining four below highlight ID, near-duplicate, and multi-hop ranking issues:

1. **`#59` (`version_conflict`, rank=2 in all 3):** *"What electricity rates apply from January 2027?"* — Gold `core_60`, top-1 `core_59`. Superseded version outranks the 2027 rate doc.
2. **`#60` (`version_conflict`, rank=2 in all 3):** *"Current first response target for priority 1 support tickets"* — Gold `core_111`, top-1 `core_110`. Older SLA doc ranks #1 over current target.
3. **`#62` (`version_conflict`, rank=2 in all 3):** *"What is the latest verification latency target in effect?"* — Gold `core_43`, top-1 `core_42`. Same version-ordering failure in reverse (`core_42` vs. `core_43`).
4. **`#30` (`exact_id`, rank=2 in all 3):** *"What was the verification latency target under SLA-VT-01?"* — Gold `core_42`, top-1 `core_43`. Adjacent SLA pair swaps rank #1 and #2.
5. **`#84` (`cross_lingual`, rank=>10 in all 3):** *"Notice period to end the French framework services contract"* — Gold `core_119`, top-1 `core_74` (BM25/hybrid) / `core_75` (dense). Fails top-10 across every retriever.
6. **`#85` (`cross_lingual`, rank=>10 BM25; rank=4 dense; rank=5 hybrid):** *"How many QR labels were made for the olive oil batch?"* — Gold `core_120`, top-1 `core_96` (BM25) / `core_109` (dense/hybrid). Cross-lingual mismatch pushes gold outside top-3.
7. **`#23` (`exact_id`, rank=2 dense & hybrid):** *"Net quantity of batch certificate VT-B07-0042"* — Gold `core_37`, top-1 `core_36`. Sibling batch certificate ranks #1 when dense/RRF pulls adjacent ID.
8. **`#27` (`exact_id`, rank=7 dense):** *"What happened in adverse event report AE-2026-0381?"* — Gold `core_94`, top-1 `core_98`. Dense clusters similar adverse event reports ahead of exact ID.
9. **`#66` (`near_duplicate`, rank=2 dense & hybrid):** *"What should I do if I miss a Zolvarin 40 mg dose?"* — Gold `core_92`, top-1 `core_91` (20 mg). Near-identical text across strengths swaps top-1.
10. **`#74` (`multi_hop`, rank=3 dense; rank=2 hybrid):** *"What dose was the patient on in AE-2026-0381 and what is the maximum daily dose of that st..."* — Gold `['core_92', 'core_94']`, top-1 `core_98` (dense) / `core_91` (hybrid). Multi-hop query needs both incident and dosing docs.

---

## Follow-Ups

- **Version conflicts (`#59`, `#60`, `#62`):** Add document metadata (`effective_date` / `superseded`) or post-retrieval filtering/boosting rather than relying only on lexical/embedding similarity.
- **Context budget (`top_k`):** Keep *Lost in the Middle* in mind when setting `top_k` for generation—putting the highest-confidence chunks at the start/end of context helps avoid middle-position attention drop-off.