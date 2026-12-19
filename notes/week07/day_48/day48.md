                                                                               |
| 48  | Sat 12 Dec | Build day: retriever comparison             | reports/retriever-comparison.md with the table and a chosen default.                      |
                                                   |


Today is Day 48 (Saturday 12 Dec), a build day on comparing retrievers, with about 3 hours planned:

1. 40 min giving all the retrievers one shared interface.
2. 60 min running the full grid of 2 chunking strategies against 5 retrievers.
3. 40 min digging into 10 of the failures.
4. 40 min writing it up.

**Task:** write `reports/retriever-comparison.md`, with the comparison table and the retriever you choose as your default.

**Check yourself:** which single change gave the biggest improvement?

**Resources:** the [DataTalksClub LLM Zoomcamp](https://github.com/DataTalksClub/llm-zoomcamp) and the paper [Lost in the Middle](https://arxiv.org/abs/2307.03172).

Thursday's work gives you a head start. Your expanded set of 123 core docs and 104 queries is uncommitted on your Mac, and so is `eval/category_breakdown.py`. That script already scores BM25, embedding search and the two combined by query category, which covers most of the grid. Its category table also points to good failures to analyse: old and new versions of the same document, and exact IDs, where embedding search does badly. If you built the Bedrock Knowledge Base on Thursday, add it as a fifth column using `eval/export_core_docs.py --map-results`.


 python eval/category_breakdown.py                                             

Loading weights: 100%|█████████████████████████████████████████████████████████████████████| 103/103 [00:00<00:00, 5469.15it/s]
Corpus: 403 docs (with distractors); queries: 104; retrievers run in-process

== bm25 ==
category             n    recall@5   recall@10         MRR     nDCG@10
----------------------------------------------------------------------
overall            104       0.971       0.981       0.923       0.933
acronym              5       1.000       1.000       0.867       0.900
baseline            20       1.000       1.000       0.975       0.982
cross_lingual        2       0.000       0.000       0.000       0.000
domain_fact          9       1.000       1.000       1.000       1.000
exact_id            12       1.000       1.000       0.958       0.969
long_doc             3       1.000       1.000       0.750       0.810
multi_hop            5       1.000       1.000       1.000       0.913
multilingual         8       1.000       1.000       1.000       1.000
near_duplicate       8       1.000       1.000       1.000       1.000
negation             9       0.889       1.000       0.907       0.928
paraphrase           9       1.000       1.000       0.856       0.891
table_number         6       1.000       1.000       1.000       1.000
version_conflict     8       1.000       1.000       0.812       0.862

== dense ==
category             n    recall@5   recall@10         MRR     nDCG@10
----------------------------------------------------------------------
overall            104       0.966       0.986       0.879       0.904
acronym              5       1.000       1.000       1.000       1.000
baseline            20       1.000       1.000       0.975       0.982
cross_lingual        2       0.500       0.500       0.125       0.215
domain_fact          9       1.000       1.000       1.000       1.000
exact_id            12       0.833       1.000       0.628       0.718
long_doc             3       1.000       1.000       0.778       0.833
multi_hop            5       0.900       0.900       0.767       0.759
multilingual         8       1.000       1.000       1.000       1.000
near_duplicate       8       1.000       1.000       0.750       0.815
negation             9       1.000       1.000       1.000       1.000
paraphrase           9       1.000       1.000       0.944       0.959
table_number         6       1.000       1.000       1.000       1.000
version_conflict     8       1.000       1.000       0.812       0.862

== hybrid ==
category             n    recall@5   recall@10         MRR     nDCG@10
----------------------------------------------------------------------
overall            104       0.990       0.990       0.925       0.942
acronym              5       1.000       1.000       1.000       1.000
baseline            20       1.000       1.000       0.975       0.982
cross_lingual        2       0.500       0.500       0.100       0.193
domain_fact          9       1.000       1.000       1.000       1.000
exact_id            12       1.000       1.000       0.917       0.938
long_doc             3       1.000       1.000       1.000       1.000
multi_hop            5       1.000       1.000       0.800       0.847
multilingual         8       1.000       1.000       1.000       1.000
near_duplicate       8       1.000       1.000       0.875       0.908
negation             9       1.000       1.000       0.944       0.959
paraphrase           9       1.000       1.000       0.944       0.959
table_number         6       1.000       1.000       1.000       1.000
version_conflict     8       1.000       1.000       0.812       0.862
(.venv) gogir@Emmanuels-MacBook-Air ai_eng_repo % python eval/failing_queries.py | tee reports/failures.txt                     
Loading weights: 100%|█████████████████████████████████████████████████████████████████████| 103/103 [00:00<00:00, 8525.85it/s]
== bm25 ==
[exact_id] #30 rank=2
   q:     What was the verification latency target under SLA-VT-01?
   gold:  ['core_42']
   top-1: core_43
[version_conflict] #59 rank=2
   q:     What electricity rates apply from January 2027?
   gold:  ['core_60']
   top-1: core_59
[version_conflict] #60 rank=2
   q:     Current first response target for priority 1 support tickets
   gold:  ['core_111']
   top-1: core_110
[version_conflict] #62 rank=2
   q:     What is the latest verification latency target in effect?
   gold:  ['core_43']
   top-1: core_42
[cross_lingual] #84 rank=>10
   q:     Notice period to end the French framework services contract
   gold:  ['core_119']
   top-1: core_74
[cross_lingual] #85 rank=>10
   q:     How many QR labels were made for the olive oil batch?
   gold:  ['core_120']
   top-1: core_96

== dense ==
[exact_id] #23 rank=2
   q:     Net quantity of batch certificate VT-B07-0042
   gold:  ['core_37']
   top-1: core_36
[exact_id] #24 rank=2
   q:     Total due on INV-2026-004471
   gold:  ['core_64']
   top-1: core_65
[exact_id] #25 rank=2
   q:     Which invoice carries purchase order PO-48817?
   gold:  ['core_63']
   top-1: core_71
[exact_id] #27 rank=7
   q:     What happened in adverse event report AE-2026-0381?
   gold:  ['core_94']
   top-1: core_98
[exact_id] #29 rank=7
   q:     NC-2026-07 corrective action due date
   gold:  ['core_54']
   top-1: core_76
[exact_id] #30 rank=2
   q:     What was the verification latency target under SLA-VT-01?
   gold:  ['core_42']
   top-1: core_43
[exact_id] #31 rank=4
   q:     Governing law in MSA-0522
   gold:  ['core_75']
   top-1: core_76
[version_conflict] #59 rank=2
   q:     What electricity rates apply from January 2027?
   gold:  ['core_60']
   top-1: core_59
[version_conflict] #60 rank=2
   q:     Current first response target for priority 1 support tickets
   gold:  ['core_111']
   top-1: core_110
[version_conflict] #62 rank=2
   q:     What is the latest verification latency target in effect?
   gold:  ['core_43']
   top-1: core_42
[near_duplicate] #63 rank=2
   q:     Compressed air leakage percentage in the 2026 survey of Plant 2
   gold:  ['core_56']
   top-1: core_55
[near_duplicate] #66 rank=2
   q:     What should I do if I miss a Zolvarin 40 mg dose?
   gold:  ['core_92']
   top-1: core_91
[near_duplicate] #67 rank=2
   q:     Should Zolvarin 20 mg be taken with food?
   gold:  ['core_91']
   top-1: core_92
[near_duplicate] #70 rank=2
   q:     Frozen peas lot of 12,000 kg produced on line 2
   gold:  ['core_36']
   top-1: core_37
[multi_hop] #74 rank=3
   q:     What dose was the patient on in AE-2026-0381 and what is the maximum daily dose of that st
   gold:  ['core_92', 'core_94']
   top-1: core_98
[multi_hop] #75 rank=2
   q:     Who is the quality manager on the frozen peas lot made on line 3 and what grade did that p
   gold:  ['core_105', 'core_37']
   top-1: core_36
[cross_lingual] #84 rank=>10
   q:     Notice period to end the French framework services contract
   gold:  ['core_119']
   top-1: core_75
[cross_lingual] #85 rank=4
   q:     How many QR labels were made for the olive oil batch?
   gold:  ['core_120']
   top-1: core_109

== hybrid ==
[exact_id] #23 rank=2
   q:     Net quantity of batch certificate VT-B07-0042
   gold:  ['core_37']
   top-1: core_36
[exact_id] #30 rank=2
   q:     What was the verification latency target under SLA-VT-01?
   gold:  ['core_42']
   top-1: core_43
[version_conflict] #59 rank=2
   q:     What electricity rates apply from January 2027?
   gold:  ['core_60']
   top-1: core_59
[version_conflict] #60 rank=2
   q:     Current first response target for priority 1 support tickets
   gold:  ['core_111']
   top-1: core_110
[version_conflict] #62 rank=2
   q:     What is the latest verification latency target in effect?
   gold:  ['core_43']
   top-1: core_42
[near_duplicate] #63 rank=2
   q:     Compressed air leakage percentage in the 2026 survey of Plant 2
   gold:  ['core_56']
   top-1: core_55
[near_duplicate] #66 rank=2
   q:     What should I do if I miss a Zolvarin 40 mg dose?
   gold:  ['core_92']
   top-1: core_91
[multi_hop] #74 rank=2
   q:     What dose was the patient on in AE-2026-0381 and what is the maximum daily dose of that st
   gold:  ['core_92', 'core_94']
   top-1: core_91
[multi_hop] #75 rank=2
   q:     Who is the quality manager on the frozen peas lot made on line 3 and what grade did that p
   gold:  ['core_105', 'core_37']
   top-1: core_36
[cross_lingual] #84 rank=>10
   q:     Notice period to end the French framework services contract
   gold:  ['core_119']
   top-1: core_74
[cross_lingual] #85 rank=5
   q:     How many QR labels were made for the olive oil batch?
   gold:  ['core_120']
   top-1: core_109

(.venv) gogir@Emmanuels-MacBook-Air ai_eng_repo % python eval/weighted_rrf.py                              
Loading weights: 100%|█████████████████████████████████████████████████████████████████████| 103/103 [00:00<00:00, 8976.15it/s]
Warning: You are sending unauthenticated requests to the HF Hub. Please set a HF_TOKEN to enable higher rate limits and faster downloads.
bm25 weight         overall       exact_id near_duplicate      multi_hop  cross_lingual     paraphrase       negation
1.0                   0.949          0.958          1.000          0.900          0.100          0.944          0.944
1.5                   0.947          0.958          1.000          0.900          0.100          0.944          0.926
2.0                   0.951          0.958          1.000          1.000          0.071          0.944          0.917
3.0                   0.944          0.958          1.000          1.000          0.062          0.926          0.917
(.venv) gogir@Emmanuels-MacBook-Air ai_eng_repo % 