Week 6 · Ingestion and chunking pipeline



Status (7 Dec 2026): Days 36–39 and 41 are partly done as local code; Day 42 (ship, exam-map, `ingest-v1.0` tag) is not done. See the table at the end of this file.
Day 38 · Wed 2 Dec · PII detection and redaction
Task: Test that asserts fake PII is masked before embedding.
Amazon Comprehend: PII detection - The managed option - detect and redact PII entities, useful for the ADR-style comparison.
Microsoft Presidio (GitHub) - The open-source redaction toolkit - the local path for masking before embedding.
Status (7 Dec 2026): done locally. `src/pii/redactor.py` and `tests/test_pii_redaction.py` exist; the 4 tests pass in the repo `.venv`.
Day 39 · Thu 3 Dec · Event-driven ingestion on AWS
Task: Upload a file to S3 and see chunks appear in your store; re-upload does not duplicate.
Status (7 Dec 2026): handler written (`src/pipeline/lambda_handler.py`); no live S3 run recorded.
AWS Lambda with Amazon S3 - The tutorial for the exact trigger your pipeline uses: S3 upload fires a Lambda.
Amazon S3 event notifications - The reference for event types and filters, including how to avoid duplicate processing.

## Week 6 status (7 Dec 2026)

| Day | Topic | Status |
|---|---|---|
| 36 | Chunking | Done. `src/chunking/chunking.py` with two strategies; counts re-run (7 Dec 2026): 6 fixed-size and 5 recursive chunks. |
| 37 | Parsing | PDF path done (`src/parsing/parse.py`, `artifacts/parsed.jsonl`: 11 records, all from one PDF). The HTML parser is written but has no sample or output in the repo. No tables, Docling or PyMuPDF. |
| 38 | PII redaction | Done locally: Presidio `redact_pii` and 4 passing tests. CI doesn't run them; they need the spaCy `en_core_web_lg` model, which isn't in `requirements*.txt`. |
| 39 | Event-driven ingestion | Handler written; no live S3 → Lambda run, no packaging, no Step Functions. |
| 40 | Rest | n/a |
| 41 | Full pipeline + reprocessing | Design and handler code (add, update, delete). No IaC, no moto test, no 100-document run. Cost estimate is now in `src/pipeline/README.md` (an estimate, not measured). |
| 42 | Ship + exam-map | Not done. No `ingest-v1.0` tag. See `day_42/day42.md`. |
