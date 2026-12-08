# Day 38 lab log: PII detection and redaction

**Topic:** PII detection and masking before embedding  
**Deliverable:** `tests/test_pii_redaction.py` asserting that fake PII is masked prior to embedding  
**Code:** `src/pii/redactor.py` + test file  
**Theory:** Amazon Comprehend PII detection (managed) · Microsoft Presidio (open-source)  
**Depends on:** Day 37 parsed JSONL output (consumed as input to the redaction step)

---

## Task status

- [ ] Reviewed Presidio Analyzer/Anonymizer API for detection and masking operators
- [ ] Reviewed Amazon Comprehend PII detection model (offset-based, async redaction for batch)
- [x] Implemented `redact_pii(text)` using Presidio with configurable operators per entity type: `src/pii/redactor.py` (typed placeholders per entity, plus a custom phone regex)
- [x] Written test asserting fake PII (name, email, phone, credit card) is absent from output: `tests/test_pii_redaction.py`
- [ ] Verified redacted text still contains sufficient semantic context for embedding: not measured; only the placeholder output below was inspected
- [x] Documented ADR-style comparison: Presidio vs. Comprehend for this pipeline (table below)

---

## ADR-style comparison: Presidio vs. Amazon Comprehend

| Dimension | Microsoft Presidio | Amazon Comprehend |
| --- | --- | --- |
| **Deployment** | Local Python library; no data leaves the machine | Managed AWS service; text is sent to the Comprehend API |
| **Detection method** | Regex + checksums + NER (spaCy/transformers) + context words | Managed NER model; returns offsets and entity types, not the sensitive text itself |
| **Redaction mode** | Synchronous; `AnonymizerEngine` applies operators inline | Real-time detection returns offsets; redaction itself requires manual offset-based replacement or an async batch job |
| **Operators** | replace, redact, mask, hash, encrypt, keep, custom | No built-in operators; you implement masking using the returned BeginOffset/EndOffset |
| **Input size limit** | No hard limit (memory-bound) | 100 KB per real-time request |
| **Languages** | Extensible via NLP models; default recognisers English-focused | English and Spanish for PII detection |
| **Data residency** | Stays local; suitable for zero-egress requirements | Requires network transmission to AWS; unsuitable if data must not leave the network |
| **Cost** | Free (open source, MIT) | Per-request pricing; batch jobs incur compute and storage costs |

**Decision for this pipeline:** Presidio. The Day 36 to 37 pipeline processes documents locally before embedding. Sending raw text to a cloud API contradicts the principle of keeping unredacted content within the processing boundary. Presidio's synchronous inline redaction fits the streaming JSONL → chunk → embed flow without introducing async job management.

---

## Experiment rules

- **Fake PII fixtures:** include a person name, email address, phone number and credit card number in the test input.
- **Masking operator:** use `replace` with `new_value="<ENTITY_TYPE>"` for all detected entities. This preserves semantic context (the embedding knows *what kind* of information was there) while removing the actual value.
- **Detection entities:** configure Presidio to detect at minimum `PERSON`, `EMAIL_ADDRESS`, `PHONE_NUMBER` and `CREDIT_CARD`.
- **Test assertion:** after redaction, assert that no original PII substring appears in the output, and that the output still contains the placeholder tokens.

---

## Results (observed 7 Dec 2026)

Running `PYTHONPATH=src .venv/bin/pytest tests/test_pii_redaction.py -v` in the repo `.venv` (Python 3.13.7, presidio 2.2.366, spaCy `en_core_web_lg` 3.8.0): 4 passed in about 3 s. It also passes without `PYTHONPATH=src`, because the test imports `src.pii.redactor` and the repo root is on `sys.path`.

```text
tests/test_pii_redaction.py::test_original_pii_absent_from_output PASSED
tests/test_pii_redaction.py::test_placeholders_present PASSED
tests/test_pii_redaction.py::test_non_pii_text_preserved PASSED
tests/test_pii_redaction.py::test_idempotent_on_clean_text PASSED
```

Redacted sample output (observed):

```text
Hello, my name is <PERSON>. Please send my statement to <EMAIL> or call me on <PHONE>. My card number is <CREDIT_CARD>.
```

---

## Observation and breakdown

- **Offset-based vs. inline redaction:** Comprehend returns `BeginOffset`/`EndOffset` and requires the caller to perform replacement manually, iterating from the end of the text toward the start to avoid offset shifting. Presidio's `AnonymizerEngine` handles this internally and exposes a simple `operators` dict for per-entity configuration. The Presidio path is less error-prone for synchronous pipelines.
- **Placeholder design:** replacing PII with typed placeholders (`<PERSON>`, `<EMAIL>`) rather than a generic `<REDACTED>` preserves semantic signal for downstream embedding. The chunk "contact <PERSON> at <EMAIL>" still conveys *what* to do; the actual identity is absent. Presidio's `replace` operator makes this trivial.
- **Detection gaps:** Presidio's default recognisers do not cover API keys, tokens or many non-English formats. For this pipeline's scope (structured PII in English documents), the coverage is adequate. A production extension would layer a regex recogniser for internal identifier patterns.
- **Test design:** the assertion tests two things independently: (1) the *value* is absent, and (2) the *placeholder* is present. A regex-only masker could pass (1) by replacing everything with asterisks, but would fail (2) by destroying the placeholder types needed for context preservation.

---

## Status / Correction (7 Dec 2026)

- The test is a smoke test: one sentence with one fake name, email, phone number and card number. It doesn't measure Presidio's recall on real documents.
- CI doesn't run it: `.github/workflows/pytest.yml` runs `tests/week02/` only, and `requirements*.txt` has no `en_core_web_lg` model, so a clean environment would fail on it.
- The Comprehend column is documentation-based; nothing was run against Comprehend.

---

## Self-check

**Why assert that fake PII is masked *before* embedding, not after?**

Embeddings are vector representations. If PII reaches the embedding model, the sensitive value is encoded into the vector and may be reconstructable via inversion attacks or leak through similarity search. Redacting after embedding is too late: the embedding *is* the leak vector. The test enforces the boundary: the string passed to `embed()` must already be free of the original PII values. This is a trust-boundary assertion, not merely a formatting check.

---

## Known limitations and next steps

- [ ] **Custom recognisers:** add regex-based recognisers for internal IDs, API keys or project-specific patterns not covered by Presidio defaults.
- [ ] **Hash-based pseudonymisation:** if downstream restoration is needed, use Presidio's `hash` or `encrypt` operator instead of `replace`. Note that `hash` uses a random salt per entity unless a fixed salt is passed.
- [ ] **Integration with Day 37:** wire `redact_pii()` into the parse → chunk pipeline so that every JSONL record's `text` field is redacted before chunking. Integrated in code (`src/pipeline/batch_ingest.py` and `lambda_handler.py` call `redact_pii`); no recorded run.
- [ ] **Batch mode with Comprehend:** if cloud processing becomes acceptable, implement an async `StartPiiEntitiesDetectionJob` path for large corpora, using Comprehend's `ONLY_REDACTION` mode.

---

## Commands

```bash
pip install presidio-analyzer presidio-anonymizer
python -m spacy download en_core_web_lg
PYTHONPATH=. .venv/bin/pytest tests/test_pii_redaction.py -v
```

---

## Next steps

- [ ] Day 39: integrate redaction into the parse → chunk pipeline; re-run the Day 37 JSONL through redaction before chunking. Integrated in code, no recorded run (see above).
- [ ] Measure the impact of placeholder tokens on chunk boundaries (do placeholders affect recursive splitter behaviour?)
- [ ] Document the trust boundary: parsed JSONL → redaction → chunking → embedding
