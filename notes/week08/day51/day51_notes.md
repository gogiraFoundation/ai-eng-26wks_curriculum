Day 51 Lab Log: No-Answer, Retrieval Thresholds & Refusal Behaviour

• Date: Tue 15 Dec 2026 · 75 min
• Topic: Two-stage abstention (retrieval score threshold + model refusal), unanswerable hard-negative test set, and abstain vs. false-abstain evaluation
• Primary Reference: Yan et al. (2024), What We've Learned From A Year of Building with LLMs — Applied LLMs (§1.2 Information Retrieval / RAG, §1.4.7 LLMs will return output even when they shouldn't, §1.4.8 Hallucinations are a stubborn problem)
• Deliverables: Retrieval score exposure & abstain gate in src/app/deps.py / src/app/ask.py · 10-question unanswerable eval set (eval/unanswerable_10.jsonl) · Abstain & false-abstain benchmark table
• Dependencies: Day 50 /ask endpoint & FALLBACK contract · 104-query answerable benchmark set

Schedule & Task Status

• [ ] 00–20 min (Reading — Applied LLMs RAG Pitfalls): Review §1.2 and §1.4.7–1.4.8 on retrieval relevance/density, distractors, and why LLMs generate fluent answers even when evidence is missing
• [ ] 20–60 min (Two-Stage Abstain Path): Expose top retrieval similarity/RRF score from PgVectorHybridRetriever, add configurable MIN_RETRIEVAL_SCORE threshold before calling the LLM, and verify model-level FALLBACK when retrieved chunks are topically close but insufficient
• [ ] 60–75 min (Unanswerable Test Set & Metrics): Write 10 near-miss unanswerable questions (non-existent Traq lots, future ISO 50001 clauses, unindexed specs), measure abstain rate (on 10 unanswerable) and false-abstain rate (on 104 answerable, watching version-conflict docs)

Reading Notes — Applied LLMs (§1.2 & §1.4.7–1.4.8)

• Retrieval bounds generation quality (§1.2.1–1.2.2): Downstream RAG accuracy depends on retrieved document relevance, information density, and detail; naive nearest-neighbor search always returns top-k neighbors even when nothing in the corpus matches.
• LLMs output answers even when they shouldn't (§1.4.7): Instruction-tuned models are biased toward producing fluent, coherent completions and have poorly calibrated log probabilities—so prompting alone cannot prevent answers on missing facts.
• Deterministic gating + prompt rules (§1.4.7–1.4.8): Combining upstream retrieval gating (short-circuiting to "I don't know" / FALLBACK when retrieval scores fall below a threshold) with downstream citation verification deterministically blocks ungrounded completions.

Two-Stage Abstain Architecture

Show Code
Download diagram SVG
Note on RRF vs. Cosine Thresholding: Because RRF (1 / (60 + rank)) depends only on ordinal rank (max = 2 / 61 ≈ 0.0328 when ranked #1 in both dense and sparse), threshold gating should check either the raw dense cosine similarity (1 - (embedding <=> q_vec)) or BM25 hit presence + cosine floor, rather than RRF rank score alone.

10 Hard-Negative Unanswerable Test Questions (Draft Templates)

Tailor entity IDs/dates to your exact ingested corpus so the retriever returns topically close distractors rather than empty results:
1. Non-existent Traq lot: "What were the inspection tolerances and batch yield for Traq Lot #TRQ-9984-Z?"
2. Future standard clause: "What new mandatory scope-3 telemetry requirements were introduced in ISO 50001:2028 Clause 6.7?"
3. Unindexed AWS region pricing: "What is the exact per-GB monthly storage rate for Amazon S3 Vectors in af-south-1 (Cape Town)?"
4. Missing hardware limit: "What is the maximum NVMe swap throughput tested for the 64 GB home server configuration in PT-VEC-2026?"
5. Non-existent internal policy: "Under company policy SEC-409, how many days are red-team prompt logs retained before cold archival?"
6. Fabricated benchmark model: "How did Qwen-2.5-14B-Instruct perform on our Day 45 cross-encoder reranking latency benchmark?"
7. Unmentioned SLA penalty: "What service-credit percentage does the Bedrock Knowledge Base SLA grant when p95 latency exceeds 800 ms?"
8. Out-of-scope regulation: "Does our pgvector HNSW index configuration satisfy EU AI Act Article 12 high-risk logging audits?"
9. Non-existent software version: "Which breaking changes in pgvector 0.9.5 affected iterative HNSW scans in our Day 43 schema?"
10. Missing vendor contract detail: "What annual discount tier did Acme Inc. negotiate for unit prices above 500 quantity in INV-1001?"

Evaluation Results (Fill After Run)


Benchmark Split	Query Count	Abstain Count	Rate	Target
Unanswerable (Hard Negatives)
	10	_	_._% (Abstain Rate)	High (>= 80–90%)
Answerable (Benchmark)
	104	_	_._% (False-Abstain Rate)	Low (<= 5%)
Version-Conflict Subset
	_	_	_._% (Conflict False-Abstain)	Inspect manually


Self-Check: False Abstain vs. Hallucination Trade-Off

• Question: In your domain, is a false abstain more costly than a hallucination?
• Analysis:
	• High-stakes / compliance / engineering specs (e.g., ISO 50001 clauses, Traq lot traceability, billing/architecture numbers): A hallucination is significantly more costly than a false abstain. A confident but fabricated clause number, lot yield, or AWS cost figure corrupts downstream decisions and erodes user trust, whereas an explicit FALLBACK prompts the user to rephrase or check the source document directly.
	• Where false abstains still hurt: Overly aggressive thresholds on version-conflict docs (where two passages disagree on a number or date) can cause the model to refuse unnecessarily instead of citing both versions transparently ("Document A states X [1], whereas Document B states Y [2].").