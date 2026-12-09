# Ingestion pipeline (Week 6)

**Status (7 Dec 2026):** local code only. No live S3 → Lambda run is recorded, nothing is deployed, and there is no `ingest-v1.0` tag.

Local runner: `bash scripts/week06/run-local-pipeline.sh` (search API on port 8001). AWS S3→Lambda runners are deferred; see `scripts/README.md`.

## What is here

- `lambda_handler.py`: S3 event handler.
  - `ObjectCreated`: download the PDF to `/tmp`, hash the raw bytes (`doc_hash`), then for each page extract text (pypdf), redact PII (Presidio, `src/pii/redactor.py`) and chunk (`src/chunking/chunking.py`, recursive). Delete the old chunks for that `source`, then POST batches of 100 to the search API's `/ingest`.
  - `ObjectRemoved`: `DELETE /vectors?source=<key>`.
  - Needs `FASTAPI_BASE_URL`.
- `batch_ingest.py`: local script that reads `artifacts/parsed.jsonl`, redacts, chunks and POSTs.

```text
S3 event → lambda_handler → pypdf → redact_pii → recursive_chunking → DELETE old source → POST /ingest → pgvector (search_docs)
```

`doc_id` is `{doc_hash[:12]}_p{page}_c{chunk_index}`, so re-uploading identical bytes produces the same ids, and updates are handled by deleting by `source` first.

## Known gaps (flagged, not fixed)

- ~~The handler POSTs a bare list~~ fixed: both `lambda_handler` and `batch_ingest` POST `{"docs": [...]}`.
- ~~S3 event keys are URL-encoded~~ fixed: `unquote_plus` on object keys.
- No handling of lifecycle expiry (`s3:LifecycleExpiration:*`) and no reconciliation job.
- PDF only; no IaC, packaging, `moto` test or Step Functions.

See `notes/week06/day_41/day41.md` for the design.

## Cost per 100 documents (estimate, not measured)

Assumptions (from `day41.md`, none measured): 5 pages per document, about 12,500 characters per document, about 50 chunks, Lambda 1024 MB, about 30 s per document, local Presidio and local embeddings (no per-token API charge). List prices, US East style; eu-north-1 prices not checked.

| Path | Estimate for 100 docs | How |
|---|---|---|
| Local Presidio + Lambda | about $0.05 | 100 × 30 s × 1 GB × $0.0000166667 per GB-s (S3 requests and storage are negligible; within the Lambda free tier it is about $0) |
| Comprehend PII detection + Lambda | about $1.30 | 12,500 units of 100 characters × $0.0001 (AWS pricing page, first tier), plus Lambda. The earlier $0.06 figure in `day41.md` used the wrong unit and rate |

The local path is much cheaper per document but bundles Presidio and a spaCy model into the Lambda package or container image, which adds cold-start time (not measured).
