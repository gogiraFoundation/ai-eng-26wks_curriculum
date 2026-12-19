Day 48 — Retrieval Evaluation, Failure Analysis, and Hybrid Weighting
1. Overview
Day 48 focused on evaluating three retrieval strategies—BM25, dense retrieval, and hybrid retrieval—against a corpus containing distractor documents. The work covered:
1. Category-level retrieval metrics.
2. Query-level failure inspection.
3. Weighted reciprocal-rank fusion (RRF) experiments.
4. A sanity check to confirm that the configurable weighted-RRF implementation reproduces the existing hybrid retriever when the BM25 weight is 1.0.
The evaluation run reported:
- Corpus: 403 documents, including distractors.
- Queries: 104.
- Retriever execution: in-process.
- Evaluation categories: acronym, baseline, cross-lingual, domain fact, exact ID, long document, multi-hop, multilingual, near duplicate, negation, paraphrase, table number, and version conflict.
The run also displayed a Hugging Face Hub warning that requests were unauthenticated. The model weights nevertheless loaded successfully in the recorded run.
2. Evaluation metrics
The category breakdown reports four retrieval metrics:
Metric	What it measures	How to read it
recall@5	Whether a relevant document appears in the first five results	Higher means relevant evidence is more likely to be retrieved near the top.
recall@10	Whether a relevant document appears in the first ten results	Higher means fewer relevant documents are missed within the inspected result window.
MRR	Mean reciprocal rank of the first relevant result	Rewards placing the first relevant document closer to rank 1.
nDCG@10	Ranking quality in the first ten results, accounting for graded relevance	Higher means relevant results are ordered more effectively near the top.
Important distinction: recall measures whether relevant material is present in the result set, while MRR and nDCG provide information about its position and ordering. A retriever can therefore have high recall@10 while still placing the best evidence too low.
3. Category-level results
3.1 BM25
Category	n	Recall@5	Recall@10	MRR	nDCG@10
Overall	104	0.971	0.981	0.923	0.933
Acronym	5	1.000	1.000	0.867	0.900
Baseline	20	1.000	1.000	0.975	0.982
Cross-lingual	2	0.000	0.000	0.000	0.000
Domain fact	9	1.000	1.000	1.000	1.000
Exact ID	12	1.000	1.000	0.958	0.969
Long document	3	1.000	1.000	0.750	0.810
Multi-hop	5	1.000	1.000	1.000	0.913
Multilingual	8	1.000	1.000	1.000	1.000
Near duplicate	8	1.000	1.000	1.000	1.000
Negation	9	0.889	1.000	0.907	0.928
Paraphrase	9	1.000	1.000	0.856	0.891
Table number	6	1.000	1.000	1.000	1.000
Version conflict	8	1.000	1.000	0.812	0.862
Observations
- BM25 performed strongly overall: recall@5 was 0.971, and MRR was 0.923.
- The clear weakness was the cross-lingual category, where both queries failed to retrieve the gold document within the top ten.
- Negation had recall@5 of 0.889, although recall@10 reached 1.000. This indicates that at least one relevant result was retrieved, but not within the first five.
- Version-conflict queries had perfect recall but lower ranking metrics (MRR 0.812, nDCG@10 0.862), suggesting that distinguishing competing versions remains a ranking challenge.
3.2 Dense retrieval
Category	n	Recall@5	Recall@10	MRR	nDCG@10
Overall	104	0.966	0.986	0.879	0.904
Acronym	5	1.000	1.000	1.000	1.000
Baseline	20	1.000	1.000	0.975	0.982
Cross-lingual	2	0.500	0.500	0.125	0.215
Domain fact	9	1.000	1.000	1.000	1.000
Exact ID	12	0.833	1.000	0.628	0.718
Long document	3	1.000	1.000	0.778	0.833
Multi-hop	5	0.900	0.900	0.767	0.759
Multilingual	8	1.000	1.000	1.000	1.000
Near duplicate	8	1.000	1.000	0.750	0.815
Negation	9	1.000	1.000	1.000	1.000
Paraphrase	9	1.000	1.000	0.944	0.959
Table number	6	1.000	1.000	1.000	1.000
Version conflict	8	1.000	1.000	0.812	0.862
Observations
- Dense retrieval achieved the highest recall@10 of the three individual systems (0.986), but its overall MRR (0.879) and nDCG@10 (0.904) were lower than BM25 and hybrid.
- Exact-ID retrieval was a notable weakness: recall@5 was 0.833, MRR was 0.628, and nDCG@10 was 0.718.
- Multi-hop and near-duplicate categories also showed ranking weaknesses.
- Dense retrieval improved the cross-lingual category relative to BM25, but performance remained weak: recall@10 was 0.500 and MRR was 0.125.
- Dense retrieval was strong on negation and paraphrase queries in this evaluation.
3.3 Hybrid retrieval
Category	n	Recall@5	Recall@10	MRR	nDCG@10
Overall	104	0.990	0.990	0.925	0.942
Acronym	5	1.000	1.000	1.000	1.000
Baseline	20	1.000	1.000	0.975	0.982
Cross-lingual	2	0.500	0.500	0.100	0.193
Domain fact	9	1.000	1.000	1.000	1.000
Exact ID	12	1.000	1.000	0.917	0.938
Long document	3	1.000	1.000	1.000	1.000
Multi-hop	5	1.000	1.000	0.800	0.847
Multilingual	8	1.000	1.000	1.000	1.000
Near duplicate	8	1.000	1.000	0.875	0.908
Negation	9	1.000	1.000	0.944	0.959
Paraphrase	9	1.000	1.000	0.944	0.959
Table number	6	1.000	1.000	1.000	1.000
Version conflict	8	1.000	1.000	0.812	0.862
Observations
- Hybrid retrieval had the strongest overall result on three of the four reported metrics:
  - Recall@5: 0.990
  - Recall@10: 0.990
  - MRR: 0.925
  - nDCG@10: 0.942
- It improved exact-ID, long-document, multi-hop, near-duplicate, and negation results relative to at least one individual retriever.
- Cross-lingual retrieval remained a major weakness. Hybrid recall@10 was 0.500, and MRR was only 0.100.
- Version-conflict performance remained at MRR 0.812 and nDCG@10 0.862, the same values shown for BM25 and dense retrieval.
3.4 Overall comparison
Retriever	Recall@5	Recall@10	MRR	nDCG@10
BM25	0.971	0.981	0.923	0.933
Dense	0.966	0.986	0.879	0.904
Hybrid	0.990	0.990	0.925	0.942
Interpretation

Hybrid retrieval is the strongest overall configuration in this run. Dense retrieval has the highest recall@10 among the individual systems, but its lower MRR and nDCG indicate weaker ordering of relevant results. BM25 is competitive overall and is particularly useful for exact lexical matches, identifiers, and terms that dense retrieval may not prioritize reliably.

The hybrid result supports retaining both lexical and semantic retrieval rather than relying on dense retrieval alone.
4. Query-level failure analysis
The failure report was generated with:
python eval/failing_queries.py | tee reports/failures.txt
The report states that 35 queries were in scope for this failure summary.
4.1 Failure counts
Retriever	Failures	Queries in scope	Failure rate
BM25	6	35	17.1%
Dense	18	35	51.4%
Hybrid	11	35	31.4%
The failure counts show that BM25 had the fewest failures in this particular 35-query slice. This does not contradict the category-level overall result in which hybrid led: the failure report is scoped to a subset of queries and exposes individual ranking failures.

The report identifies six queries that failed for all three retrievers:
- #30
- #59
- #60
- #62
- #84
- #85
These shared failures are high-priority investigation targets because changing the balance between BM25 and dense retrieval alone did not eliminate them in the recorded configurations.
4.2 BM25 failures
Query	Category	Gold document	BM25 top result	Gold rank
#84 — Notice period to end the French framework services contract	Cross-lingual	core_119	core_74	>10
#85 — How many QR labels were made for the olive oil batch?	Cross-lingual	core_120	core_96	>10
#30 — Verification latency target under SLA-VT-01	Exact ID	core_42	core_43	2
#59 — Electricity rates from January 2027	Version conflict	core_60	core_59	2
#60 — Current first response target for priority 1 support tickets	Version conflict	core_111	core_110	2
#62 — Latest verification latency target in effect	Version conflict	core_43	core_42	2
Pattern

BM25's failures fall into two groups:
1. Cross-lingual misses: the gold documents were outside the top ten.
2. Close version/identifier confusions: the correct document was ranked second, immediately behind a competing document.
This distinction matters. The first group is a retrieval-coverage problem; the second is primarily a top-rank discrimination problem.
4.3 Dense retrieval failures
The dense retriever had 18 failures in the 35-query scope.
Query	Category	Gold document(s)	Dense top result	Gold rank
#84 — Notice period to end the French framework services contract	Cross-lingual	core_119	core_75	>10
#85 — QR labels made for the olive oil batch	Cross-lingual	core_120	core_109	4
#23 — Net quantity of batch certificate VT-B07-0042	Exact ID	core_37	core_36	2
#24 — Total due on INV-2026-004471	Exact ID	core_64	core_65	2
#25 — Invoice carrying purchase order PO-48817	Exact ID	core_63	core_71	2
#27 — Adverse event report AE-2026-0381	Exact ID	core_94	core_98	7
#29 — NC-2026-07 corrective action due date	Exact ID	core_54	core_76	7
#30 — Verification latency target under SLA-VT-01	Exact ID	core_42	core_43	2
#31 — Governing law in MSA-0522	Exact ID	core_75	core_76	4
#74 — Dose in AE-2026-0381 and maximum daily dose	Multi-hop	core_92, core_94	core_98	2
#75 — Quality manager for frozen peas lot from line 3 and product grade	Multi-hop	core_105, core_37	core_36	2
#63 — Compressed air leakage percentage in Plant 2's 2026 survey	Near duplicate	core_56	core_55	2
#66 — What to do after missing a Zolvarin 40 mg dose	Near duplicate	core_92	core_91	2
#67 — Whether Zolvarin 20 mg should be taken with food	Near duplicate	core_91	core_92	2
#70 — Frozen peas lot of 12,000 kg produced on line 2	Near duplicate	core_36	core_37	2
#59 — Electricity rates from January 2027	Version conflict	core_60	core_59	2
#60 — Current first response target for priority 1 support tickets	Version conflict	core_111	core_110	2
#62 — Latest verification latency target in effect	Version conflict	core_43	core_42	2
Pattern

Dense retrieval's errors are concentrated in:
- Exact identifiers and reference codes.
- Similar or near-duplicate documents.
- Multi-hop questions requiring more than one supporting document.
- Version conflicts where two documents contain closely related values.
- Cross-lingual retrieval.
Many dense failures still placed the gold document within the top ten, but often not at rank 1. This is consistent with its relatively high recall@10 and lower MRR.
4.4 Hybrid retrieval failures
The hybrid retriever had 11 failures in the 35-query scope.
Query	Category	Gold document(s)	Hybrid top result	Gold rank
#84 — Notice period to end the French framework services contract	Cross-lingual	core_119	core_74	>10
#85 — QR labels made for the olive oil batch	Cross-lingual	core_120	core_109	5
#23 — Net quantity of batch certificate VT-B07-0042	Exact ID	core_37	core_36	2
#30 — Verification latency target under SLA-VT-01	Exact ID	core_42	core_43	2
#74 — Dose in AE-2026-0381 and maximum daily dose	Multi-hop	core_92, core_94	core_91	2
#75 — Quality manager for frozen peas lot from line 3 and product grade	Multi-hop	core_105, core_37	core_36	2
#63 — Compressed air leakage percentage in Plant 2's 2026 survey	Near duplicate	core_56	core_55	2
#66 — What to do after missing a Zolvarin 40 mg dose	Near duplicate	core_92	core_91	2
#59 — Electricity rates from January 2027	Version conflict	core_60	core_59	2
#60 — Current first response target for priority 1 support tickets	Version conflict	core_111	core_110	2
#62 — Latest verification latency target in effect	Version conflict	core_43	core_42	2
Pattern

Hybrid retrieval reduces the number of failures relative to dense retrieval, but several errors remain:
- Cross-lingual query #84 is still a severe miss.
- Exact-ID query #30 remains a rank-2 confusion.
- Multi-hop queries still need better evidence coverage and/or ordering.
- Near-duplicate and version-conflict pairs remain difficult to distinguish.
The hybrid system therefore improves broad retrieval quality but does not fully solve fine-grained document discrimination.
5. Weighted reciprocal-rank fusion experiment
The weighted-RRF experiment was run with:
python eval/weighted_rrf.py
The experiment varied the BM25 weight while reporting overall MRR and selected category MRR values.
5.1 Results
BM25 weight	Overall MRR	Exact ID	Near duplicate	Multi-hop	Cross-lingual	Paraphrase	Negation
1.0	0.925	0.917	0.875	0.800	0.100	0.944	0.944
1.5	0.947	0.958	1.000	0.900	0.100	0.944	0.926
2.0	0.951	0.958	1.000	1.000	0.071	0.944	0.917
3.0	0.944	0.958	1.000	1.000	0.062	0.926	0.917
5.2 Interpretation
Increasing the BM25 contribution improved overall MRR from 0.925 at weight 1.0 to 0.951 at weight 2.0.

The strongest recorded overall MRR was therefore achieved at BM25 weight 2.0.

Notable category effects:
- Exact ID: increased from 0.917 to 0.958 at weights 1.5–3.0.
- Near duplicate: increased from 0.875 to 1.000 at weights 1.5–3.0.
- Multi-hop: increased from 0.800 to 1.000 at weights 2.0 and 3.0.
- Cross-lingual: declined from 0.100 at weight 1.0 to 0.071 at weight 2.0 and 0.062 at weight 3.0.
- Paraphrase: stayed at 0.944 through weight 2.0, then declined slightly to 0.926 at weight 3.0.
- Negation: declined from 0.944 to 0.917 as the BM25 weight increased.
Trade-off

A larger BM25 weight appears to help categories where exact lexical terms, identifiers, and close document wording are important. However, it appears to hurt cross-lingual retrieval and slightly reduce performance on some semantic categories.

The best weight depends on the desired balance. Based on overall MRR alone, 2.0 is the best of the tested settings. It should not be treated as universally optimal because cross-lingual MRR becomes worse.
5.3 Sanity check
The experiment included this check:
Sanity check (w=1.0 vs make_hybrid_retriever): 0.925 vs 0.925 (delta +0.000) [OK]
This confirms that the weighted-RRF implementation at BM25 weight 1.0 reproduced the existing hybrid retriever's MRR exactly in the recorded test. The check is useful evidence that the new weighting parameter preserves the previous configuration at its baseline value.
6. Consolidated findings
Finding 1 — Hybrid is strongest overall
Hybrid achieved the best overall recall@5, recall@10, MRR, and nDCG@10 in the category breakdown. It is the strongest general-purpose retriever among the three configurations evaluated.
Finding 2 — Dense retrieval has good coverage but weaker ranking
Dense retrieval achieved recall@10 of 0.986, but MRR was 0.879. Relevant documents were often present in the top ten without being ranked highly enough.
Finding 3 — BM25 is valuable for identifiers and lexical precision
BM25 performed strongly on exact-ID and several structured categories. Dense retrieval showed more exact-ID failures, while the weighted-RRF results suggest that increasing BM25's contribution can improve exact-ID and near-duplicate MRR.
Finding 4 — Cross-lingual retrieval is the clearest shared weakness
Both cross-lingual queries are difficult:
- Query #84 fails badly for all three retrievers, with the gold result beyond rank 10.
- Query #85 is also missed by BM25 and is only retrieved at rank 4 by dense and rank 5 by hybrid.
Increasing the BM25 weight does not address this weakness; the weighted-RRF table shows cross-lingual MRR falling as BM25 weight increases.
Finding 5 — Version conflicts are ranking-discrimination problems
The three shared version-conflict queries all place the gold result at rank 2. The competing top result is a closely related document. The system retrieves the right evidence, but the ranking does not consistently prefer the requested version or effective date.
Finding 6 — Near duplicates and multi-hop questions need targeted attention
The dense and hybrid failure reports show confusions between similar records and incomplete handling of questions requiring multiple gold documents. Weighted RRF improves the reported category MRR for both near duplicates and multi-hop queries, but individual hybrid failures remain.
7. Recommended next steps
The following are proposed follow-up experiments based on the observed results; they are recommendations, not outcomes already demonstrated by the Day 48 run.
Priority 1 — Investigate the two cross-lingual queries
Start with queries #84 and #85 and inspect:
- The language used in each query.
- The language and wording of the gold document.
- Whether the query and gold document use translated, transliterated, or domain-specific terms.
- Whether metadata or language-aware query expansion could bridge the wording gap.
- Whether a multilingual embedding model or translation-assisted retrieval changes the gold document's rank.
Evaluate changes specifically on the cross-lingual category so that improvements are not hidden by the larger baseline categories.
Priority 2 — Test BM25 weight 2.0 as a candidate configuration
Weight 2.0 produced the best overall MRR in the recorded sweep (0.951) and reached 1.000 MRR for near-duplicate and multi-hop categories.

Before adopting it as the default:
- Re-run the complete evaluation.
- Compare recall@5, recall@10, MRR, and nDCG@10, not MRR alone.
- Track cross-lingual, paraphrase, and negation performance as guardrails.
- Confirm that the result is stable across repeated runs and any intended evaluation splits.
Priority 3 — Improve version-aware ranking
For queries #59, #60, and #62, examine the gold and competing documents side by side. Potential ranking signals to investigate include:
- Effective date and validity period.
- Explicit status such as current, superseded, or historical.
- Version number or revision identifier.
- Whether the query asks for the latest value or a value effective from a specified date.
The failure pattern suggests that retrieval needs to distinguish not just topical similarity, but also temporal and version relevance.
Priority 4 — Improve exact-ID handling
Inspect exact-ID failures such as #23, #24, #25, #27, #29, #30, and #31. Consider whether exact identifier matches should receive an explicit lexical boost or whether identifiers should be extracted and matched as structured fields.

Use the gold document rank as the primary diagnostic: some failures are rank-2 confusions, while others are lower-ranked (for example, ranks 4 and 7).
Priority 5 — Inspect multi-hop evidence coverage
For #74 and #75, verify whether both gold documents are present in the candidate set and whether the ranking strategy preserves evidence for each part of the question. A useful follow-up evaluation should measure retrieval of all required documents, not only whether one relevant document appears near the top.
Priority 6 — Keep a regression table
For each retrieval change, record:
- Overall metrics.
- Category-level metrics.
- The six queries that failed for all three original retrievers.
- The 35-query failure counts.
- The best and worst category changes relative to the baseline.
This will help prevent an improvement in aggregate MRR from masking regressions in a small but important category.
8. Reproducibility and run commands
The Day 48 notes contain three evaluation commands:
# Category-level metrics for BM25, dense, and hybrid retrieval
python eval/category_breakdown.py

# Query-level failure report
python eval/failing_queries.py | tee reports/failures.txt

# Weighted reciprocal-rank fusion experiment
python eval/weighted_rrf.py
The recorded environment prompt indicates that the commands were run inside an activated virtual environment (.venv) from the ai_eng_repo project directory.

The category-breakdown output reported 403 corpus documents, 104 queries, and in-process retrievers. The failure summary separately reported 35 queries in scope. These are different reported scopes and should not be conflated.

The output also included the warning:
Warning: You are sending unauthenticated requests to the HF Hub.
Please set a HF_TOKEN to enable higher rate limits and faster downloads.
The warning did not prevent the recorded weights from loading. Setting HF_TOKEN may improve Hub access limits and download behavior, but the supplied log does not show that authentication changed retrieval quality.
9. Day 48 conclusion
Day 48 established a strong baseline for retrieval evaluation and identified where the system still struggles.

The main result is that hybrid retrieval is the best overall approach in the category breakdown, while the weighted-RRF sweep shows that increasing the BM25 weight can improve ranking quality further. Among the tested settings, BM25 weight 2.0 achieved the highest overall MRR (0.951).

The most important unresolved issue is cross-lingual retrieval. Version conflicts, exact identifiers, near duplicates, and multi-hop questions are the next most useful areas for targeted analysis. The six queries that fail across all three retrievers provide a focused regression set for the next iteration.

Suggested direction: retain hybrid retrieval, evaluate BM25 weight 2.0 as a candidate rather than an unquestioned default, and prioritize cross-lingual and version-aware improvements with category-level regression checks.