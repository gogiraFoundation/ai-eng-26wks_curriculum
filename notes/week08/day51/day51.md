Day 51 — No-Answer and Refusal Behaviour
Planned duration: 75 minutes
Focus: Retrieval-augmented generation (RAG), abstention, refusal behaviour, and calibration
Date in original notes: Tuesday 15 December
Learning objectives
By the end of this session, the RAG system should:
1. Abstain when the retrieved evidence is too weak to support an answer.
2. Abstain when the model cannot establish an answer from the supplied context.
3. Preserve answerability for legitimate questions, including exact-ID, paraphrase, multilingual, multi-hop, and version-conflict queries.
4. Be evaluated on both unanswerable and answerable questions so that improved refusal behaviour does not simply make the system refuse everything.
Session plan
Time	Activity
20 min	Read the RAG pitfalls section of Applied LLMs.
40 min	Implement or inspect an abstention path based on retrieval confidence and model uncertainty.
15 min	Create and run 10 questions that the knowledge base cannot answer. Keep them close enough to the indexed material that retrieval still returns plausible chunks.
Examples of useful negative tests include a Traq lot that does not exist, a policy identifier absent from the documentation, or a clause from a later version of a standard.
Evaluation task
Measure two separate outcomes:
- Unanswerable abstention rate: the proportion of questions with no supporting evidence for which the system correctly abstains.
- False-abstain rate: the proportion of answerable questions for which the system incorrectly abstains.
The working evaluation set contains 10 unanswerable questions and 104 answerable questions. Version-conflict questions deserve particular attention: the system should identify the applicable evidence or explain the conflict, rather than silently refusing or selecting a version without justification.

The benchmark targets recorded in the evaluation output were:
Measure	Target
Unanswerable abstention rate	≥ 80%
Answerable false-abstain rate	≤ 5%
Version-conflict abstentions	Inspect individually
Environment and smoke test
The local LLM provider reported by the application was ollama.

The available local models shown by ollama were:
Model	Parameter size	Quantisation	Context length
qwen2.5:7b	7.6B	Q4_K_M	32,768
llama3.2:latest	3.2B	Q4_K_M	131,072
A basic provider smoke test succeeded:
provider: ollama
LLM OK: 'OK'
A request to POST /ask for “How does RAG store knowledge?” returned the configured abstention response:
{
  "query": "How does RAG store knowledge?",
  "answer": "I cannot answer this based on the provided context.",
  "cited_chunks": [],
  "invalid_citations": [],
  "malformed_citations": [],
  "uncited_claims": [],
  "source_url_missing_count": 0
}
This confirms that the endpoint can return an abstention response. It does not, by itself, establish that the abstention decision is correctly calibrated.

A separate answerable query about low-cost serverless vector storage in eu-north-1 received an answer citing two retrieved chunks. The returned chunks supported the claims about Amazon S3 Vectors and the illustrative cost comparison, but both had source_url: null; the response therefore reported two missing source URLs. This is a citation/provenance issue to track separately from abstention accuracy.
Baseline calibration results
The first completed evaluation used MIN_RETRIEVAL_SCORE=0.0.
Split	Questions	Abstentions	Rate	Target
Unanswerable	10	10	100.0%	≥ 80%
Answerable	104	10	9.6%	≤ 5%
Version-conflict subset	8	1	12.5%	Inspect
Interpretation
The baseline correctly abstained on all 10 unanswerable questions. However, it also refused 10 of the 104 answerable questions, giving a false-abstain rate of 9.6%—above the 5% target.

The result is therefore promising but not calibrated well enough. The system is conservative, and the next step is to reduce unnecessary abstentions without allowing unsupported answers.
Answerable categories requiring review
Category	Questions	Abstentions	False-abstain rate
Exact ID	12	3	25.0%
Paraphrase	9	2	22.2%
Acronym	5	1	20.0%
Multi-hop	5	1	20.0%
Near-duplicate	8	1	12.5%
Version conflict	8	1	12.5%
Cross-lingual	2	1	50.0%
The baseline categories with no abstentions were baseline, negation, multilingual, table-number, long-document, and domain-fact queries. These zero-abstention results should not be interpreted as proof that every answer in those categories was correct.
Retrieval-score distribution
The recorded top retrieval-score percentiles were:
Answerable set (n = 104)	Score
Minimum	0.0838
5th percentile	0.4340
10th percentile	0.4555
Median	0.6483
Maximum	0.8608
The unanswerable-question scores ranged from 0.3120 to 0.6859:
Test ID	Top score
unans_02	0.3120
unans_05	0.4531
unans_08	0.4673
unans_10	0.4944
unans_04	0.5432
unans_06	0.5832
unans_01	0.6146
unans_07	0.6230
unans_03	0.6451
unans_09	0.6859
Important calibration observation: retrieval similarity alone cannot reliably distinguish answerable from unanswerable questions in this sample. The score ranges overlap substantially. For example, the lowest answerable score (0.0838) is below every unanswerable score, while several unanswerable questions have scores above the answerable 10th percentile. A single global threshold will therefore create a trade-off between missed abstentions and false abstentions.
Threshold experiment: 0.30
A follow-up run was attempted with:
MIN_RETRIEVAL_SCORE=0.30
The experiment was not completed reliably. The server readiness check in one attempt used an incomplete URL (http://127.0.0), another attempt used a placeholder command (...) that the evaluator rejected, and a later run was interrupted. The repeated terminal output includes a zero-abstention benchmark, but it is not sufficiently tied to a clean, completed run to treat as a valid result.

There is also a comment in the original shell notes saying that a threshold of 0.30 “catches only unans_02”. That statement is inconsistent with the recorded scores: unans_02 has a score of approximately 0.312, so a rule that abstains when top_score < 0.30 would not catch it. A threshold slightly above 0.312 and no higher than 0.453 would catch only that one unanswerable item in this particular set, assuming the comparison is strictly “below threshold”. It may also abstain on answerable questions, so both splits must be rerun to measure the effect.

Conclusion: the 0.30 experiment is inconclusive. Do not report its apparent 0% abstention result as a successful calibration.
Additional quality checks
The evaluation output also identified answerable responses where citation integrity did not pass. The following queries were listed for investigation:
- ans_001 — low-cost serverless vectors in eu-north-1
- ans_023 — KB-OPS-12 ingestion job failed because a chunk exceeded the input limit
- ans_040 — motor speed controller for fans and pumps
- ans_041 — phone camera cannot read a product code
- ans_042 — debtor-days definition
- ans_045 — meaning of EnPI
- ans_048 — whether staff can claim alcohol on expenses
- ans_050 — whether a failed check digit automatically means a label is counterfeit
- ans_067 — what to do after missing a Zolvarin 40 mg dose
- ans_079 — password reset question in French
- ans_097 — escalation steps and deadlines for suspected counterfeit scan clusters
- ans_104 — safe cooling time for cooked food before storage
These are citation/provenance checks, not necessarily abstention failures. Review whether the retrieved evidence supports each answer, whether citations are valid, and whether source URLs are available. Do not treat a fluent answer as correct merely because the system did not abstain.
Recommended next steps
1. Make the evaluation repeatable. Start the API, wait for a successful health/readiness response, then run the evaluator once. Save the application log and JSONL results under distinct filenames for each threshold.
2. Sweep thresholds rather than guessing. Test a small range of thresholds around the observed score distribution. For every run, record unanswerable abstention rate, answerable false-abstain rate, and category-level results.
3. Inspect the 10 false abstentions. Start with exact-ID, paraphrase, acronym, multi-hop, near-duplicate, version-conflict, and cross-lingual cases. Determine whether the problem is retrieval, ranking, context construction, or model uncertainty.
4. Keep retrieval and model abstention separate. Record whether a refusal came from the retrieval-score gate or from the model's evidence assessment. The original output includes expected-stage mismatches for unans_05, unans_06, and unans_08; investigate whether the observed stage matches the intended design.
5. Evaluate answer quality and citation integrity independently. A system can have a low false-abstain rate while still producing unsupported or poorly cited answers.
6. Re-run the full 10 + 104 set after every meaningful change. Keep the same evaluation questions so that results remain comparable.
Check yourself
In your domain, is a false abstain more costly than a hallucination?

Consider the consequence of each failure:
- A false abstain withholds an answer that the documentation could have supported.
- A hallucination presents unsupported information as if it were established fact.
For a traceability or compliance workflow, an unsupported claim about a product, lot, certification, or regulatory requirement may be materially more damaging than asking the user to provide more evidence. The right operating point should be chosen from the consequences of errors, then validated against the measured benchmark—not selected from retrieval scores alone.
Session outcome
- [x] Local Ollama provider smoke test passed.
- [x] Abstention response observed from POST /ask.
- [x] Baseline evaluation completed: 10/10 unanswerable abstentions.
- [x] Baseline false-abstain rate measured: 10/104 (9.6%).
- [ ] Reduce false abstentions to 5% or below without weakening unsupported-answer protection.
- [ ] Complete and validate the threshold sweep.
- [ ] Review the 12 answerable cases flagged for citation-integrity checks.
- [ ] Re-run the complete evaluation and save a clean final report