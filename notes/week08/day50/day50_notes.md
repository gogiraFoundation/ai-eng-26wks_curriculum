Day 50 — Grounding and Citations
- Duration: 75 minutes
- Primary reference: Lewis et al. (2020), Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks
- Paper: https://arxiv.org/abs/2005.11401
- Core objective: Enforce context-only generation with numbered [n] citations, validate citation integrity after generation, log uncited claims, and return cited chunks with source URLs from /ask.
Scope note: The RAG paper provides the architectural foundation for retrieval-augmented generation and latent-document marginalisation. The strict context-only prompt, inline citation convention, citation validator, and /ask response contract are application-level controls developed for this project; they are not a complete citation-validation system specified by the paper.

1. Session goals
By the end of this session, the system should:
1. Supply the generator with a clearly numbered set of retrieved context passages.
2. Instruct the generator to answer only from those passages.
3. Require a citation marker for every factual claim.
4. Return an exact refusal when the retrieved context is insufficient.
5. Validate citation syntax and bounds before returning the response.
6. Detect and log answer units that do not contain citations.
7. Return only the chunks actually cited, preserving their source URLs.
8. Make the answer and its provenance available through /ask.
The central design principle is that retrieval, generation, and citation validation are separate stages. A prompt encourages grounded behaviour, but application code must inspect the output before treating citations as valid.
2. Reading notes — RAG paper introduction
2.1 Parametric-only model limitations
A conventional pre-trained language model stores learned information in its parameters. The paper calls this parametric memory. The introduction identifies several limitations:
- Knowledge is implicit in model weights rather than stored as individually addressable records.
- Expanding or revising the model's knowledge is difficult compared with editing an external document store.
- It is difficult to inspect exactly which stored information influenced a prediction.
- Models can produce hallucinations: plausible-sounding output that is not supported by the intended evidence.
These limitations matter for knowledge-intensive tasks, where answers depend on specific facts and users may need to verify the evidence behind a response.
2.2 Non-parametric memory
The paper describes non-parametric memory as an external, retrieval-based knowledge store. In its experimental architecture:
- The external collection is a Wikipedia passage index.
- A neural retriever selects passages relevant to the input.
- A sequence-to-sequence generator conditions on the input and retrieved passage content.
Unlike knowledge encoded only in model weights, the external index can be inspected and replaced. This makes retrieved material more directly accessible for maintenance and provenance.
2.3 Hybrid memory
RAG combines two complementary components:
Component	Memory type	Responsibility
Sequence-to-sequence generator	Parametric	Generates answers using learned language and task capabilities.
Retriever and document index	Non-parametric	Finds external passages relevant to the current input.
The paper uses a pre-trained DPR retriever and a BART generator. The retriever returns candidate passages; the generator uses those passages with the original input to produce text.

The important architectural idea is not simply “search, then paste results into a prompt”. The paper defines a probabilistic model in which retrieved documents are latent variables and their contributions are marginalised when estimating output probability.
2.4 Provenance and updateability
The paper identifies provenance and knowledge updating as open problems for parametric-only models. Retrieval creates an inspectable evidence path: a system can expose which passages were retrieved and used as context.

The external memory can also be replaced to update the knowledge available to the system without retraining the generator. The paper demonstrates index hot-swapping as a way to update non-parametric memory.

Engineering interpretation: return the exact cited chunks and their source URLs alongside the answer. This gives the client or auditor a concrete trail to inspect. A retrieved chunk is not automatically proof that every generated statement is entailed by it; citation presence and citation correctness are different checks.
3. Deeper technical notes — RAG-Sequence and RAG-Token
The paper presents two formulations for marginalising over retrieved documents. Both retrieve a top-\(K\) set of passages for input \(x\), but they differ in how documents contribute to generated sequence \(y\).

Let:
- \(x\): input question or prompt.
- \(y=(y_1,\ldots,y_N)\): generated output sequence.
- \(z\): retrieved document or passage.
- \(p_\eta(z\mid x)\): retriever probability for document \(z\) given input \(x\).
- \(p_\theta(y_i\mid x,z,y_{1:i-1})\): generator probability for token \(y_i\), conditioned on the input, document, and previous tokens.
- top-K: the \(K\) highest-ranked retrieved documents used in the approximation.
3.1 RAG-Sequence
RAG-Sequence treats the retrieved document as one latent variable for the entire output sequence. For each candidate document, the generator scores the complete answer conditioned on that document. The model then marginalises over the retrieved documents:
\[
p_{\text{RAG-Sequence}}(y\mid x)
\approx
\sum_{z\in\operatorname{topK}(p_\eta(\cdot\mid x))}
p_\eta(z\mid x)\,p_\theta(y\mid x,z)
\]
The sequence probability can be expanded autoregressively:
\[
p_\theta(y\mid x,z)
=
\prod_{i=1}^{N}
p_\theta(y_i\mid x,z,y_{1:i-1})
\]
Intuition: each candidate passage gets an opportunity to explain the answer as a whole. The final sequence probability combines document-conditioned sequence probabilities, weighted by the retriever's document probabilities.

Practical implication: this formulation is useful when one source passage or one coherent evidence context should support the whole answer. It does not guarantee that the final answer cites one source; explicit citation rendering remains an application-level feature.
3.2 RAG-Token
RAG-Token marginalises over documents separately for each output token:
\[
p_{\text{RAG-Token}}(y\mid x)
\approx
\prod_{i=1}^{N}
\sum_{z\in\operatorname{topK}(p_\eta(\cdot\mid x))}
p_\eta(z\mid x)\,
p_\theta(y_i\mid x,z,y_{1:i-1})
\]
Intuition: at each generation step, the model combines token probabilities from retrieved documents. Different documents can contribute to different tokens in the same answer.

Practical implication: this can help when an answer needs to combine facts distributed across multiple passages. The paper's Jeopardy question-generation discussion illustrates how different documents can become influential for different parts of an output.
3.3 Main differences
Dimension	RAG-Sequence	RAG-Token
Marginalisation	Over documents for the complete sequence	Over documents separately for each token
Evidence contribution	One latent document explains the sequence in each mixture component	Different documents can contribute at different token positions
Strength	Coherent document-level conditioning	Flexible combination of information across documents
Decoding	More involved; sequence-level marginal likelihood does not reduce to ordinary single-beam decoding	Can use a standard autoregressive beam decoder with the marginalised token transition
Potential cost	Thorough decoding may require additional generator forward passes	Token-level mixture is evaluated at each generation step
3.4 Decoding distinction
RAG-Token can be decoded using a standard autoregressive beam-search procedure after defining a marginalised next-token distribution.

RAG-Sequence is more involved. Its likelihood is not a conventional per-token likelihood under one shared beam. The authors describe:
- Thorough decoding: generate candidate hypotheses per document, then evaluate missing hypothesis/document combinations with additional forward passes before marginalising.
- Fast decoding: approximate away document/hypothesis combinations that did not appear in the relevant document's beam, reducing additional computation.
This distinguishes the theoretical model from an efficient inference implementation.
3.5 What the paper's results say
The paper evaluates RAG on open-domain question answering, abstractive question answering, Jeopardy question generation, and fact verification. It reports strong open-domain QA results and finds that RAG generations are more specific, diverse, and factual than a parametric-only BART baseline in its generation experiments.

The paper also discusses a division of labour: retrieved documents can guide the generator toward specific facts, while parametric knowledge can help complete or express the answer.

Important limitation: probabilistic marginalisation does not establish that a generated sentence is entailed by a particular displayed citation. The paper does not define the exact [n] citation protocol used in this session. The project must implement and test that additional provenance layer.
4. Grounding and citation system prompt
The generation prompt should bind the model to retrieved context and make the citation format unambiguous.
4.1 Recommended prompt
You are a grounded question-answering assistant.

Answer the user's question using ONLY the numbered context passages below.

Rules:
1. Do not use outside knowledge, assumptions, or unsupported extrapolations.
2. Every factual claim must be supported by one or more supplied passages.
3. Put the supporting passage number in square brackets at the end of
   the sentence or claim, for example [1] or [1][2].
4. You may cite only passage numbers that appear in the supplied context.
5. Do not invent sources, URLs, passage numbers, quotations, or facts.
6. If the context does not contain enough information to answer the question,
   reply exactly:
   I cannot answer this based on the provided context.
7. If only part of the question can be answered, state only the supported
   part and make the limitation clear, with citations.
8. Keep citations adjacent to the claims they support.
9. Do not add a citation unless the cited passage actually supports the claim.

Context:
[1] {chunk_1_text}
[2] {chunk_2_text}
...

Question:
{user_query}
4.2 Prompt construction requirements
The application should:
- Number chunks at the point where the final prompt is assembled.
- Use the same ordered chunk list for prompt construction and citation validation.
- Keep a stable mapping from prompt index to the original chunk record.
- Keep source metadata in application state; do not rely on the model to reproduce URLs.
- Avoid silently changing chunk order between generation and validation.
- Apply token-budget limits before numbering, or preserve the final numbering map after truncation.
The model should return citation indices, not source URLs. URLs should be attached by trusted application code from retrieved chunk records.
4.3 Refusal behaviour
The exact fallback string is:
I cannot answer this based on the provided context.
Compare the trimmed answer to this exact value. If the model returns the fallback, the API should not fabricate citations or attach unrelated chunks.

A partial answer is different from a full refusal. If some claims are supported and others are not, the prompt asks the model to provide only the supported portion and make the limitation clear.
5. Post-generation citation verification
The verifier is a quality-control layer between generation and the API response.

The original simple approach uses:
re.findall(r"\[(\d+)\]", answer)
That catches [1] and [2], but does not support ranges such as [1-3]. A simple punctuation-based sentence split also has edge cases: abbreviations such as e.g., Dr., and et al., decimal numbers, and Markdown list formatting can cause incorrect boundaries.
5.1 Validation stages
1. Recognise markers: parse single indices ([2]), adjacent citations ([1][3]), comma-separated citations ([1, 3]), and ranges ([1-3]).
2. Expand ranges: convert [1-3] into indices 1, 2, 3.
3. Validate bounds: every index must be between 1 and the number of supplied chunks.
4. Record invalid citations: retain invalid values for diagnostics; never use them to select chunks.
5. Audit answer units: inspect prose sentences and Markdown list items for citation coverage.
6. Exclude non-claims: do not flag blank lines, headings, code-fence contents, or standalone formatting markers.
7. Preserve citation order: return unique valid indices in first-appearance order.
8. Attach trusted source data: map valid indices back to original chunk text and URL.
9. Log problems: emit warnings for uncited claims and invalid references.
10. Return diagnostics: include enough information for monitoring and tests.
5.2 Reference implementation
This implementation uses only the Python standard library. It supports single citations, comma-separated citations, adjacent citations, and numeric ranges. It also performs a conservative Markdown-aware claim audit.
from __future__ import annotations

import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

FALLBACK = "I cannot answer this based on the provided context."

# Accepted examples: [1], [1][2], [1, 2], [1-3], [1, 3-5]
CITATION_RE = re.compile(r"\[(\d+(?:\s*(?:,|-)\s*\d+)*)\]")

ABBREVIATIONS = {
    "e.g.", "i.e.", "etc.", "vs.", "mr.", "mrs.", "ms.",
    "dr.", "prof.", "sr.", "jr.", "st.", "no.", "fig.",
    "approx.", "dept.", "inc.", "ltd.", "co.", "u.s.", "u.k.",
    "et al.",
}


def expand_citation_body(body: str) -> list[int]:
    """Expand '1, 3-5' into [1, 3, 4, 5]."""
    values: list[int] = []

    for part in re.split(r"\s*,\s*", body.strip()):
        if "-" in part:
            left, right = map(
                int, re.split(r"\s*-\s*", part, maxsplit=1)
            )
            if right < left:
                values.extend([left, right])
            else:
                values.extend(range(left, right + 1))
        else:
            values.append(int(part.strip()))

    return values


def extract_citations(
    answer: str,
) -> tuple[list[int], list[dict[str, Any]]]:
    """Return citation indices in appearance order and malformed ranges."""
    found: list[int] = []
    malformed: list[dict[str, Any]] = []

    for match in CITATION_RE.finditer(answer):
        body = match.group(1)
        found.extend(expand_citation_body(body))

        if "-" in body:
            parts = re.split(r"\s*-\s*", body)
            if len(parts) == 2 and int(parts[1]) < int(parts[0]):
                malformed.append({
                    "marker": match.group(0),
                    "reason": "descending citation range",
                    "start": match.start(),
                })

    return found, malformed


def mask_code_fences(text: str) -> str:
    """Remove fenced code blocks from the prose claim audit."""
    return re.sub(
        r"(?ms)^[ \t]*(```|~~~).*?^[ \t]*\1[ \t]*$",
        "",
        text,
    )


def split_sentences(text: str) -> list[str]:
    """
    Conservative sentence splitter.
    Protects common abbreviations and decimal points before splitting.
    This is a heuristic, not a full linguistic parser.
    """
    protected = text

    for abbreviation in sorted(ABBREVIATIONS, key=len, reverse=True):
        protected = re.sub(
            re.escape(abbreviation),
            abbreviation.replace(".", "<DOT>"),
            protected,
            flags=re.IGNORECASE,
        )

    protected = re.sub(r"(?<=\d)\.(?=\d)", "<DOT>", protected)

    pieces = re.split(
        r"(?<=[.!?])\s+(?=[A-Z0-9(\"'`])",
        protected,
    )
    return [
        piece.replace("<DOT>", ".").strip()
        for piece in pieces
        if piece.strip()
    ]


def extract_claim_units(answer: str) -> list[str]:
    """
    Produce prose sentences and Markdown list-item units for citation audit.
    Headings, fenced code blocks, and horizontal rules are excluded.
    """
    text = mask_code_fences(answer)
    units: list[str] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        if re.match(r"^#{1,6}\s+", line):
            continue

        line = re.sub(r"^(?:[-*+]|\d+[.)])\s+", "", line)

        if re.fullmatch(r"[-*_]{3,}", line):
            continue

        if line.startswith("|"):
            if re.fullmatch(r"\|?[\s:|-]+\|?", line):
                continue
            units.append(line)
            continue

        units.extend(split_sentences(line))

    return units


def verify_and_attach_sources(
    answer: str,
    chunks: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Validate citation references and attach cited chunks.

    Expected chunk shape:
        {"text": "...", "source_url": "https://..."}
    Citation indices are 1-based and map to chunks[index - 1].
    """
    cleaned_answer = answer.strip()

    if cleaned_answer == FALLBACK:
        return {
            "answer": cleaned_answer,
            "cited_chunks": [],
            "invalid_citations": [],
            "malformed_citations": [],
            "uncited_claims": [],
        }

    citation_numbers, malformed = extract_citations(cleaned_answer)

    invalid = sorted({
        number for number in citation_numbers
        if number < 1 or number > len(chunks)
    })

    valid_in_order = list(dict.fromkeys(
        number for number in citation_numbers
        if 1 <= number <= len(chunks)
    ))

    uncited_claims: list[str] = []
    for unit in extract_claim_units(cleaned_answer):
        if not CITATION_RE.search(unit):
            uncited_claims.append(unit)
            logger.warning("Uncited claim detected: %s", unit)

    for number in invalid:
        logger.warning(
            "Invalid citation index [%s]; retrieved chunk count is %s",
            number,
            len(chunks),
        )

    for item in malformed:
        logger.warning("Malformed citation marker: %s", item)

    cited_chunks = []
    for number in valid_in_order:
        chunk = chunks[number - 1]
        cited_chunks.append({
            "id": number,
            "text": chunk["text"],
            "source_url": chunk.get("source_url"),
        })

    return {
        "answer": cleaned_answer,
        "cited_chunks": cited_chunks,
        "invalid_citations": invalid,
        "malformed_citations": malformed,
        "uncited_claims": uncited_claims,
    }
5.3 Implementation caveats
This is a practical baseline, not a complete natural-language understanding system.
- Sentence splitting is heuristic. Unusual abbreviations, initials, quotations, and multilingual punctuation can still need special handling.
- The list auditor treats a list item as a claim unit. For nested or multi-sentence list items, consider parsing Markdown into an abstract syntax tree and auditing each paragraph/list block.
- Ranges are numeric and inclusive. [1-3] expands to three citations.
- Descending ranges such as [3-1] are reported as malformed; they should not be silently interpreted.
- The code checks whether a citation exists and points to an available chunk. It does not prove that the chunk semantically supports the claim.
- A citation can be syntactically valid but irrelevant. Semantic entailment checking requires a separate evaluation stage, such as human review or a carefully evaluated claim-to-evidence verifier.
- A model could place one citation at the end of a paragraph containing several claims. The prompt should require claim-adjacent citations; stricter validation should audit each sentence independently.
- Do not treat an empty or missing source_url as a valid public source. Add URL presence and scheme validation if the API contract requires every cited chunk to have a usable URL.
6. Citation integrity — what is and is not verified
Level	Question	Covered by the reference verifier?
Syntax	Does the answer contain a recognised citation marker?	Yes
Bounds	Does the marker refer to a supplied chunk index?	Yes
Coverage	Does each audited claim unit contain a citation?	Yes, heuristically
Semantic support	Does the cited chunk actually support the claim?	No
The presence of [2] is not proof that source 2 supports the sentence.

For stronger assurance, add a separate claim-evidence validation stage:
1. Split the answer into atomic factual claims.
2. Associate each claim with its cited chunk or chunks.
3. Check whether the cited evidence entails, contradicts, or does not address the claim.
4. Record the result and, where appropriate, require review or regenerate the answer.
5. Keep semantic checking separate from deterministic index and syntax checks.
A semantic verifier can itself make mistakes, so measure it against labelled examples rather than treating it as infallible.
7. /ask endpoint response contract
The endpoint returns the user query, grounded answer, and only the passages cited by the generated answer. The application—not the model—supplies each chunk's text and source URL.
7.1 Example response
{
  "query": "How does RAG store and update world knowledge?",
  "answer": "RAG combines a parametric sequence-to-sequence generator with a non-parametric dense passage index [1]. The external index can be replaced to update the system's available knowledge without retraining the generator [2].",
  "cited_chunks": [
    {
      "id": 1,
      "text": "RAG models combine a pre-trained parametric seq2seq generator with a non-parametric dense vector index.",
      "source_url": "https://arxiv.org/abs/2005.11401"
    },
    {
      "id": 2,
      "text": "The non-parametric memory can be replaced to update the model's knowledge as the world changes.",
      "source_url": "https://arxiv.org/abs/2005.11401"
    }
  ],
  "invalid_citations": [],
  "malformed_citations": [],
  "uncited_claims": []
}
7.2 Suggested response schema
Field	Type	Meaning
query	string	Original user query
answer	string	Generated answer, including inline citations
cited_chunks	array	Unique valid cited chunks in order of first citation
cited_chunks[].id	integer	1-based context index used in the answer
cited_chunks[].text	string	Original retrieved chunk text
cited_chunks[].source_url	string or null	Trusted source URL stored with the chunk
invalid_citations	integer array	Out-of-range citation indices
malformed_citations	object array	Citation markers that could not be accepted safely
uncited_claims	string array	Audited claim units without a citation
7.3 Endpoint flow
User query
   |
   v
Retrieve top-k chunks
   |
   v
Assign stable context indices [1], [2], ... [k]
   |
   v
Build context-only generation prompt
   |
   v
Generate answer
   |
   v
Parse citations and expand ranges
   |
   v
Validate index bounds and audit claim coverage
   |
   +------ invalid / uncited diagnostics ------> logs / metrics
   |
   v
Map valid cited indices to original chunk records
   |
   v
Return answer + cited_chunks + diagnostics
7.4 API behaviour and trust boundaries
- The model must never be trusted to supply the authoritative source URL.
- Citation indices must map to the exact chunk ordering used in the prompt.
- Invalid citation indices must never be used to index the chunk list.
- Only valid cited chunks should be returned in cited_chunks.
- Keep invalid citation and uncited-claim diagnostics for monitoring.
- Do not silently convert invalid citations into valid ones.
- Decide explicitly whether invalid or uncited answers should be returned with warnings, regenerated, or rejected. The example contract preserves the answer and reports diagnostics.
- Avoid logging sensitive source text or user content unnecessarily. Prefer structured diagnostics, stable document IDs, and redacted excerpts where appropriate.
8. Suggested tests for the verifier
Test case	Example answer fragment	Expected result
Single citation	The index is external [1].	Citation 1 valid
Adjacent citations	The claim uses two sources [1][2].	Citations 1 and 2 valid
Comma-separated citations	The claim is supported [1, 2].	Citations 1 and 2 valid
Citation range	The evidence spans sources [1-3].	Citations 1, 2, and 3 valid
Mixed range	See [1, 3-4].	Citations 1, 3, and 4 valid
Duplicate citation	The result is stated twice [1]. Later, again [1].	Cited chunk 1 attached once
Out-of-range index	This is supported [9]. with two chunks	Invalid citation 9
Zero index	This is supported [0].	Invalid citation 0
Descending range	See [3-1].	Malformed range
Uncited sentence	The result is established. [1]	First sentence should be flagged by sentence-level audit
Abbreviation	The result is e.g. documented in the report [1].	Avoid splitting at e.g.
Decimal	The score was 3.14 [1].	Do not split at decimal point
Markdown list	- The index is replaceable [1].	List item is cited
Uncited Markdown list	- The index is replaceable.	List item is logged
Heading	## Summary	Not treated as a factual claim
Fenced code	Code example containing [99]	Not counted as an answer citation
Exact fallback	Exact refusal string	Empty cited chunks and diagnostics
8.1 Minimal pytest examples
def test_range_expansion():
    numbers, malformed = extract_citations("Evidence [1-3].")
    assert numbers == [1, 2, 3]
    assert malformed == []


def test_comma_and_range():
    numbers, malformed = extract_citations("Evidence [1, 3-4].")
    assert numbers == [1, 3, 4]
    assert malformed == []


def test_out_of_bounds_is_not_attached():
    chunks = [
        {"text": "First source", "source_url": "https://example.com/1"}
    ]
    result = verify_and_attach_sources("Claim [2].", chunks)

    assert result["invalid_citations"] == [2]
    assert result["cited_chunks"] == []


def test_duplicate_sources_are_attached_once():
    chunks = [
        {"text": "First source", "source_url": "https://example.com/1"}
    ]
    result = verify_and_attach_sources(
        "Claim A [1]. Claim B [1].", chunks
    )

    assert [item["id"] for item in result["cited_chunks"]] == [1]


def test_exact_fallback_has_no_sources():
    result = verify_and_attach_sources(FALLBACK, [])

    assert result["cited_chunks"] == []
    assert result["invalid_citations"] == []
    assert result["uncited_claims"] == []
Before production use, add tests for the exact Markdown forms emitted by the chosen model and client, and run the test suite against a labelled set of generated answers.
9. Operational logging and monitoring
The verifier should emit structured signals that make grounding regressions visible.

Recommended counters and measurements:
- citation_invalid_count: number of out-of-range citation references.
- citation_malformed_count: number of malformed citation markers.
- answer_uncited_claim_count: number of answer units without citations.
- answer_cited_chunk_count: number of unique valid chunks attached.
- answer_refusal_count: number of exact context-insufficient refusals.
- answer_validation_failure_rate: proportion of answers with at least one validation issue.
- source_url_missing_count: cited chunks without a usable source URL.
Useful log fields:
{
  "event": "answer_citation_validation",
  "request_id": "request-id",
  "invalid_citations": [],
  "malformed_citation_count": 0,
  "uncited_claim_count": 0,
  "cited_chunk_ids": [1, 2],
  "validation_passed": true
}
Use a request identifier and document/chunk IDs for traceability. Avoid putting full user queries or sensitive source contents into logs unless there is a clear retention and access policy.
10. Recommended implementation sequence
1. Stable retrieval mapping: create a deterministic, ordered list of retrieved chunk records.
2. Prompt assembly: number exactly that list and include the context-only rules.
3. Generation: call the model with the assembled prompt.
4. Citation parsing: parse single indices, comma lists, and numeric ranges.
5. Bounds validation: reject out-of-range references from source attachment.
6. Coverage audit: inspect sentences and Markdown list items for missing citations.
7. Source attachment: map valid indices to original chunk text and trusted URL.
8. API response: return the answer, cited chunks, and diagnostics.
9. Regression tests: test valid, invalid, missing, duplicate, and malformed citations.
10. Monitoring: measure citation quality over time and inspect representative failures.
A stricter production policy can add a regeneration or rejection step when the answer contains invalid citations or uncited claims. That policy should be explicit and tested; it should not be hidden inside the source-attachment function.
11. Session completion checklist
- [x] Read the introduction of arXiv:2005.11401.
- [x] Summarise parametric memory, non-parametric memory, provenance, and index updateability.
- [x] Write a context-only system prompt requiring [n] inline citations.
- [x] Define an exact insufficient-context fallback.
- [x] Specify post-generation citation extraction and bounds validation.
- [x] Define uncited-claim logging.
- [x] Define the /ask response contract with cited chunk text and source URLs.
- [x] Expand the notes with RAG-Sequence and RAG-Token marginalisation and decoding.
- [x] Extend the reference verifier to handle citation ranges, comma-separated indices, Markdown list items, common abbreviations, and decimals.
- [x] Identify the distinction between syntactic citation validation and semantic evidence support.
- [ ] Integrate the verifier into the actual /ask route.
- [ ] Run the verifier tests against the repository's test suite.
- [ ] Add production metrics and decide the policy for invalid or uncited answers.
12. Day 50 conclusion
Day 50 moves the RAG system from retrieval-conditioned generation toward auditable, citation-aware answering.

The RAG paper provides the architectural foundation: combine parametric generation with external non-parametric memory, and marginalise over retrieved passages when generating output. RAG-Sequence uses one latent document for the complete sequence in each mixture component, while RAG-Token marginalises document contributions at each token.

The application layer adds stricter controls for this project:
- Context-only generation.
- Numbered inline citations.
- An explicit refusal when evidence is insufficient.
- Deterministic citation parsing and bounds checks.
- Logging for uncited claims.
- Source chunk and URL attachment in /ask.
The key engineering lesson is that a citation marker is a reference, not proof of support. Syntax, index validity, claim coverage, and semantic entailment are separate quality dimensions. The first three can be checked with deterministic application code and careful parsing; semantic support needs its own evaluation or verification process.

## 12. Day 50 conclusion

Day 50 moves the RAG system from retrieval-conditioned generation toward auditable, citation-aware answering.

The RAG paper provides the architectural foundation: combine parametric generation with external non-parametric memory, and marginalise over retrieved passages when generating outputs. On top of that foundation, production systems require deterministic application-level controls—numbered context prompts, strict refusal fallbacks, post-generation bounds checking, and claim-coverage audits—so that every returned `[n]` citation maps reliably to a trusted source chunk and URL.



Next step: integrate the verifier into /ask, add the test cases above, and measure invalid-citation and uncited-claim rates on a representative evaluation set.
References
1. Lewis, P. et al. (2020; revised 2021). Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Full HTML paper (version 4): https://arxiv.org/html/2005.11401v4