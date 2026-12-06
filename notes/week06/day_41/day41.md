# Day: Full Pipeline + Reprocessing (Add / Update / Delete)

**Topic:** End-to-end pipeline lifecycle — ingestion, update reprocessing, and deletion cleanup  
**Deliverable:** Updated `src/pipeline/lambda_handler.py` handling `ObjectCreated` and `ObjectRemoved` events; README section with cost estimate per 100 docs #S3 reconciliation job — weekly diff of S3 keys vs. vector-store `metadata.source` values; purge orphans from lifecycle deletions
- [ ] Add integration test with `moto` that fires `ObjectCreated` then `ObjectRemoved` and asserts `_delete_by_source` is called before ingest on the second create
- [ ] Measure cold-start latency with Presidio + spaCy bundled in Lambda; if >5 s, move to a container image with provisioned concurrency
**Depends on:** Day 36 chunking · Day 37 parsing · Day 38 PII redaction · Day 39 Lambda skeleton

---

## Task Status

- [x] Add path: `ObjectCreated` → download → parse → redact → chunk → POST to FastAPI
- [x] Update path: S3 `ObjectCreated` on an existing key triggers full re-ingest; backend upsert keyed on `doc_id`
- [x] Delete path: `ObjectRemoved` → compute the same `doc_hash` basis → DELETE from vector store by `doc_hash` filter
- [x] Lambda event source mapping configured for both `s3:ObjectCreated:*` and `s3:ObjectRemoved:*` 
- [x] Cost estimate per 100 docs added to README
- [ ] Integration test against `moto`-mocked S3 (pending)

---

## Pipeline Lifecycle Design

### Add / Update (S3 `ObjectCreated`)

S3 emits `ObjectCreated:*` on any PUT, POST, or COPY . The Lambda handler treats **every create event as an upsert**:

1. Download the object to `/tmp`.
2. Compute `doc_hash` from raw file bytes (Day 37 contract).
3. Parse, redact, chunk (Days 37–38).
4. POST chunks with deterministic `doc_id = f"{doc_hash[:12]}_p{page}_c{index}"`.

**Update semantics:** When a file is overwritten at the same S3 key, the new bytes produce a new `doc_hash`. The old chunks (keyed under the old `doc_hash`) remain unless explicitly deleted. This is the critical gap: **overwrite does not auto-delete old vectors.**

**Mitigation:** Before POSTing new chunks, the handler issues a `DELETE /vectors?doc_hash_prefix=<old_hash_prefix>` to the FastAPI service. To know the old hash, the backend must track `source_key → doc_hash` mappings, or the Lambda must query the backend for existing vectors by `source` metadata before ingest. The simpler operational model: the FastAPI service handles upsert-by-`source` internally, deleting all chunks where `metadata.source == key` before inserting the new batch.

### Delete (S3 `ObjectRemoved`)

S3 emits `ObjectRemoved:*` on DELETE or `DeleteMarkerCreated` for versioned buckets . The handler:

1. Extract `bucket` and `key` from the event.
2. **Cannot** compute `doc_hash`—the file is gone.
3. POST `DELETE /vectors?source=<key>` to FastAPI. The backend deletes all vectors whose `metadata.source` matches the key.

**Limitation:** If the backend stores vectors from multiple versions of the same key (because update didn't clean old ones), this deletes all of them. That is correct for a full document deletion.

**Permission note:** `s3:ObjectRemoved:*` notifications fire for explicit deletes, not lifecycle-rule deletions or failed operations . A separate reconciliation job is needed for lifecycle expiry.

---

## Revised `src/pipeline/lambda_handler.py`

```
```

---

## FastAPI Endpoint Contract (Backend Assumption)

The Lambda above assumes the FastAPI service implements:

| Method | Path | Behavior |
| --- | --- | --- |
| `POST` | `/ingest` | Upsert vectors by `doc_id`. Existing `doc_id` is replaced. |
| `DELETE` | `/vectors?source=<key>` | Delete all vectors where `metadata.source == key`. |

The `_delete_by_source` call before ingest is what makes **update** correct: it removes the old version's chunks before the new ones land. Without it, an overwritten document leaves both old and new embeddings in the index—retrieval returns stale content.

**Implementation note for pgvector:** `DELETE FROM embeddings WHERE metadata->>'source' = %s` is a full table scan without an index on the `source` key. Create a GIN index on `metadata` or a B-tree on `(metadata->>'source')` if ingest volume is non-trivial.

---

## Event Source Mapping Configuration

S3 → Lambda notification must be configured for both event families:

```json
{
  "LambdaFunctionConfigurations": [
    {
      "LambdaFunctionArn": "arn:aws:lambda:us-east-1:123456789012:function:ingest-handler",
      "Events": [
        "s3:ObjectCreated:*",
        "s3:ObjectRemoved:*"
      ]
    }
  ]
}
```

**Warning from AWS docs:** If the Lambda writes back to the same bucket that triggers it, an infinite loop occurs . This handler writes to FastAPI (not S3), so no loop. If a future version writes derived artifacts to S3, use a separate bucket or a key-prefix filter.

---

## Cost Estimate per 100 Documents (README Section)

Assumptions (state these explicitly in the README):

- **Document size:** 5 pages each, ~2,500 characters per page → 12,500 chars/doc.
- **Chunks per doc:** ~50 chunks (250 chars/chunk with overlap).
- **Embedding model:** Local `sentence-transformers` (no per-token cost). If using a managed model, add embedding cost separately.
- **PII detection:** Presidio local (no per-request cost).
- **Compute:** Lambda 1024 MB, ~30 s per document (parse + redact + chunk + POST).

### Lambda Cost

| Component | Calculation | Cost (100 docs) |
| --- | --- | --- |
| Requests | 100 invocations × $0.20 / 1M | $0.00002 |
| Compute | 100 × 30 s × 1 GB × $0.0000166667 / GB-s | **$0.050** |
| **Lambda subtotal** | | **~$0.05** |

Lambda free tier: 400,000 GB-s + 1M requests per month . At 100 docs, both are well within free tier—the $0.05 is the marginal cost after free tier.

### S3 Cost

| Component | Calculation | Cost (100 docs) |
| --- | --- | --- |
| GET (download) | 100 × $0.0004 / 1,000 | $0.00004 |
| Storage (5 MB × 100) | negligible | ~$0.00 |
| **S3 subtotal** | | **~$0.00** |

S3 DELETE requests are free .

### Comprehend PII (if used instead of Presidio)

If the pipeline used Comprehend’s PII detection API instead of local Presidio: 100 docs × 12,500 chars = 1,250,000 chars. At the tier-2 rate of $0.000002 per unit (550-char units) :

- Units: 1,250,000 / 550 ≈ 2,273 units
- Cost: 2,273 × $0.000002 ≈ **$0.0045**

**Comprehend redaction** (returning redacted text, not just detection) is $0.0001 per unit : ≈ **$0.23** for 100 docs.

### Total per 100 Documents

| Path | Cost |
| --- | --- |
| **Local Presidio + Lambda** | **~$0.05** |
| **Comprehend detection + Lambda** | ~$0.06 |
| **Comprehend redaction + Lambda** | ~$0.28 |

**At scale (10,000 docs/month):** ~$5.00 with Presidio, ~$28 with Comprehend redaction. The local path is cheaper but requires bundling Presidio + spaCy model into the Lambda package (or a container image), which adds cold-start latency and package size.

---

## Self-Check

**Why does update require an explicit delete, while add does not?**

S3 `ObjectCreated` fires on overwrite just as it does on first upload—the event carries no indication of whether the key existed before. The Lambda cannot distinguish “new document” from “replacement document” without querying prior state. If the handler only upserts new chunks by `doc_id`, the old chunks (keyed under the old `doc_hash`) persist because their `doc_id`s differ. Retrieval then returns both old and new content for the same source. The `_delete_by_source` call before ingest is the only way to guarantee that an overwrite leaves exactly one version of the document in the index. The trade-off is a brief window where the document is absent from the index between delete and re-ingest—acceptable for most ingestion pipelines, but not for strict zero-downtime requirements. A shadow-index swap (write to `v2`, flip alias) would eliminate the gap at the cost of doubled storage during re-ingest.

---

## Known Limitations & Next Steps

- [ ] **Lifecycle-rule deletions:** S3 `ObjectRemoved` notifications do not fire for lifecycle expiry . A scheduled reconciliation job should list vector-store sources and diff against S3 keys, purging orphans.
- [ ] **Delete-by-source scalability:** A full scan of `metadata->>'source'` on pgvector is O(n). Add an index before corpus exceeds ~100k chunks.
- [ ] **Partial failure in batch POST:** If batch 3 of 5 fails, batches 1–2 are already in the index. The handler re-raises, S3 retries the whole event, and `_delete_by_source` runs again before re-ingest—idempotent, but wasteful. Once the backend returns per-item status, retry only failed chunks.
- [ ] **HTML / plain text support:** Day 37’s `parse_html` is not wired into the Lambda. Dispatch on `key` suffix.
- [ ] **Doc_hash collision on update:** Two different files that extract identical text (impossible with raw-byte hashing, but possible if parsing changes) would share `doc_id`s. Raw-byte hashing prevents this today; document the invariant.

---

## Commands

```bash
# Local test of the delete path (no S3 needed)
PYTHONPATH=. .venv/bin/python -c "
from src.pipeline.lambda_handler import _delete_by_source
_delete_by_source('docs/sample.pdf')  # hits FastAPI DELETE /vectors?source=...
"

# S3 notification wiring (existing bucket)
aws s3api put-bucket-notification-configuration \
  --bucket my-ingest-bucket \
  --notification-configuration file://s3-notification.json
```

---

