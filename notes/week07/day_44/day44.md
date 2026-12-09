# Day 44: BM25 and hybrid search

**Topic:** BM25 (lexical search), hybrid retrieval and Reciprocal Rank Fusion (RRF)

---

## 1. BM25 (lexical / keyword search)

- **What it is:** a classic statistical ranking algorithm that matches exact words between the query and the documents.
- **How it scores:** it boosts documents that contain rare query words (inverse document frequency) and rewards multiple occurrences of a word up to a saturation limit (term frequency), while penalising very long documents so they do not dominate unfairly.
- **Where it shines vs. dense search:** dense embeddings catch meaning (for example matching "canine" to "dog"). BM25 nails exact strings such as error codes, product SKUs, function names (`eval_recall.py`) or acronyms that embedding models often blur.
- **Why `bm25s`:** traditional Python BM25 libraries score slowly on the fly. `bm25s` precomputes token scores into sparse NumPy/SciPy matrices so queries run in milliseconds.

---

## 2. Hybrid search

- **What it is:** running BM25 (keyword) and dense vector search (semantic) in parallel on the same query, then merging the two ranked lists into one final top-k list.
- **Why you need it:** in the Day 43 distractor run, dense retrieval missed 1 of 20 targets. Hybrid search is a safety net: if dense misses an exact keyword match, BM25 can catch it; if BM25 misses a paraphrased concept, dense can catch it.

---

## 3. Reciprocal Rank Fusion (RRF)

- **The problem it solves:** BM25 outputs unbounded positive scores (for example 14.82), while dense cosine similarity sits between -1 and 1 (for example 0.83). You cannot add those scales without normalising first, and min-max normalisation breaks easily when one list has an outlier.
- **How RRF works:** it ignores raw scores and uses only rank positions (1, 2, 3, …) in each list:

\[
\text{RRF score}(d) = \frac{1}{k + \text{rank}_{\text{BM25}}(d)} + \frac{1}{k + \text{rank}_{\text{Dense}}(d)}
\]

  where \(k\) is a smoothing constant (usually 60), so rank 1 does not overwhelm rank 2.
- **Why it helps:** documents near the top of both lists get the highest combined score, and a document ranked 1 in either list still gets a strong boost, without touching score scales.

---

## Quick comparison for the Day 44 lab

| Retriever | Matches on | Strength | Weakness |
| --- | --- | --- | --- |
| Dense (`pgvector`) | Embedding similarity | Synonyms, paraphrasing, intent | Misses exact IDs, rare jargon, acronyms |
| Sparse (`bm25s`) | Exact token overlap | Exact names, codes, specific terms | Misses synonyms (for example "car" vs "automobile") |
| Hybrid (RRF) | Rank fusion of both | Best overall recall and MRR | Slightly more plumbing to run two indexes |


# BM25 alone, no server
python eval/retrieval_eval.py --backend bm25 --with-distractors

# Dense + BM25 hybrid (seed the HTTP dense side first)
python eval/retrieval_eval.py --seed --with-distractors
python eval/retrieval_eval.py --backend hybrid --with-distractors

])


(.venv) gogir@Emmanuels-MacBook-Air ai_eng_repo % python -c "
import sys; sys.path.insert(0, '.')
from src.vectors_search.eval_recall import CORE_DOCS, generate_distractors
print('CORE_DOCS[0]:', CORE_DOCS[0])
print('distractor[0]:', generate_distractors(1)[0])
"
CORE_DOCS[0]: {'doc_id': 'core_1', 'content': 'Amazon S3 Vectors stores up to 2 billion vectors per index with pay-as-you-go pricing in eu-north-1.', 'category': 'aws', 'metadata': {'id': 1}}
distractor[0]: {'doc_id': 'distractor_1', 'content': 'This is distractor document number 1 discussing general concepts in Python programming and software engineering best practices.', 'category': 'distractor', 'metadata': {'id': 1000}}
(.venv) gogir@Emmanuels-MacBook-Air ai_eng_repo % clear
(.venv) gogir@Emmanuels-MacBook-Air ai_eng_repo % python eval/retrieval_eval.py --backend bm25 --with-distractors                             
--- Retriever evaluation (bm25, 20 queries) ---                                                           
recall@5  : 1.0000
recall@10 : 1.0000
MRR       : 1.0000
(.venv) gogir@Emmanuels-MacBook-Air ai_eng_repo % python eval/retrieval_eval.py --stub
python eval/retrieval_eval.py --seed
python eval/retrieval_eval.py
--- Retriever evaluation (stub, 2 queries) ---
recall@5  : 1.0000
recall@10 : 1.0000
MRR       : 0.6667
Seeded 20 documents into the search index.
--- Retriever evaluation (dense, 20 queries) ---
recall@5  : 0.9500
recall@10 : 0.9500
MRR       : 0.9250
--- Retriever evaluation (dense, 20 queries) ---
recall@5  : 0.9500
recall@10 : 0.9500
MRR       : 0.9250
(.venv) gogir@Emmanuels-MacBook-Air ai_eng_repo % python eval/retrieval_eval.py --backend bm25 --with-distractors
--- Retriever evaluation (bm25, 20 queries) ---                                                           
recall@5  : 1.0000
recall@10 : 1.0000
MRR       : 1.0000
(.venv) gogir@Emmanuels-MacBook-Air ai_eng_repo % 