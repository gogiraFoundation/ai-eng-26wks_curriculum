# Day 39: event-driven ingestion pipeline (AWS Lambda handler)

**Topic:** Wiring parse → redact → chunk → ingest into an S3-triggered Lambda  
**Deliverable:** `src/pipeline/lambda_handler.py` that processes an S3 `ObjectCreated` event end to end  
**Theory:** AWS Lambda event sources · boto3 S3 client · FastAPI ingestion endpoint  
**Depends on:** Day 36 `recursive_chunking` · Day 37 parsing · Day 38 `redact_pii`

---

## Task status

- [x] Lambda handler skeleton: iterate S3 event records, download to `/tmp`
- [x] PDF text extraction via `pypdf`
- [x] `doc_hash` via `compute_doc_hash` (raw file bytes)
- [x] PII redaction via `redact_pii` (Day 38)
- [x] Recursive chunking via `recursive_chunking` (Day 36)
- [x] Build `documents_to_ingest` payload with `doc_id`, `content`, `category`, `metadata`
- [x] POST to FastAPI ingest endpoint in bounded batches
- [x] Robust `/tmp` cleanup via `try/finally`
- [x] Error handling and exception propagation for Lambda retry semantics

---

## Review findings: issues addressed in the revised design

### 1. `doc_hash` is computed from raw file bytes, not extracted text

Hashing extracted text couples the hash to the parser version (for example, changes in `pypdf` alter text extraction, causing spurious re-indexing). Hashing raw file bytes (`compute_doc_hash(Path(download_path))`) provides a stable, content-addressed identifier.

### 2. Page metadata preservation

Day 37 established page and section tracking. The revised handler iterates page by page, scoping chunks to their respective page numbers (`page_num`) rather than collapsing the entire document into a single unscoped text blob.

### 3. Bounded batch POSTs and timeouts

Unbounded payloads (hundreds of chunks from large PDFs) risk request body limits and timeouts. The revised handler splits payloads into batches of 100 with explicit timeouts (`POST_TIMEOUT_SECONDS = 30`).

### 4. `/tmp` container hygiene

Lambda containers persist across invocations. If an exception occurs mid-execution, temporary files can accumulate and exhaust the 512 MB `/tmp` limit. A `try/finally` block guarantees cleanup on both success and failure.

### 5. Proper retry signalling

Catching and swallowing exceptions while returning `{"status": "success"}` causes S3 event source mappings to lose failed documents silently. Re-raising exceptions allows AWS to handle retries or route poison messages to a Dead Letter Queue (DLQ).

---

## Status / Correction (7 Dec 2026)

- **Not run live.** No S3 upload → Lambda → store run is recorded, the function isn't packaged or deployed, and Step Functions isn't used. By the code, re-uploading identical bytes gives the same `doc_id`s and the handler deletes by `source` first, so it should not duplicate, but that is untested.
- **API mismatch.** The handler POSTs a bare JSON list to `/ingest`, but `src/vectors_search/search_api.py` (since `fb9cd76`) expects `{"docs": [...]}`, so it would get a 422 as written.
- **Key encoding.** S3 event keys are URL-encoded (spaces arrive as `+`). The handler doesn't `unquote_plus` the key, so objects with spaces or special characters would fail to download.
- **Retry wording.** S3 → Lambda is an asynchronous invocation, not an event source mapping. Lambda retries a failed async invocation up to 2 more times, then drops the event unless an on-failure destination or DLQ is configured. Re-raising is still right.
- **Imports.** The handler imports `src.chunking…` and `src.pii…`; `batch_ingest.py` imports `chunking…` and `pii…`. The two need different `PYTHONPATH` settings.
- **Scope.** PDF only; `parse_html` isn't wired in.
