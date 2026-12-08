# Day 41: full pipeline and reprocessing (add / update / delete)

**Topic:** End-to-end pipeline lifecycle: ingestion, update reprocessing and deletion cleanup  
**Deliverable:** Updated `src/pipeline/lambda_handler.py` handling `ObjectCreated` and `ObjectRemoved` events; README section with a cost estimate per 100 docs  
**Depends on:** Day 36 chunking · Day 37 parsing · Day 38 PII redaction · Day 39 Lambda skeleton

**Further items from the syllabus excerpt:**

- [ ] S3 reconciliation job: weekly diff of S3 keys vs. vector-store `metadata.source` values; purge orphans from lifecycle deletions
- [ ] Add an integration test with `moto` that fires `ObjectCreated` then `ObjectRemoved` and asserts `_delete_by_source` is called before ingest on the second create
- [ ] Measure cold-start latency with Presidio + spaCy bundled in Lambda; if over 5 s, move to a container image with provisioned concurrency

> **Status / Correction (7 Dec 2026):** the add, update and delete logic exists as code in `src/pipeline/lambda_handler.py`, but there is no live run, no IaC (bucket, Lambda, state machine), no `moto` test and no timed 100-document run. The cost section is an estimate, now copied (with a correction to the Comprehend rows) into `src/pipeline/README.md`.

---

## Task status

- [x] Add path: `ObjectCreated` → download → parse → redact → chunk → POST to FastAPI (code only; no live run)
- [x] Update path: S3 `ObjectCreated` on an existing key triggers a full re-ingest; backend upsert keyed on `doc_id`
- [x] Delete path: `ObjectRemoved` → DELETE from vector store by `source` key (`_delete_by_source`; the object is gone, so `doc_hash` can't be computed)
- [ ] S3 notification configured for both `s3:ObjectCreated:*` and `s3:ObjectRemoved:*`: an example config is further down; there is no record it was applied to a bucket
- [x] Cost estimate per 100 docs added to README: `src/pipeline/README.md` was empty until 7 Dec 2026; it now holds the estimate (not a measured run)
- [ ] Integration test against `moto`-mocked S3 (pending)
- [ ] IaC for bucket, Lambda and state machine (not done)
- [ ] Run on 100 documents and record time and cost (not done; the cost below is an estimate)

---

## Pipeline lifecycle design

### Add / update (S3 `ObjectCreated`)

S3 emits `ObjectCreated:*` on any PUT, POST or COPY. The Lambda handler treats **every create event as an upsert**:

1. Download the object to `/tmp`.
2. Compute `doc_hash` from raw file bytes (Day 37 contract).
3. Parse, redact and chunk (Days 37 to 38).
4. POST chunks with deterministic `doc_id = f"{doc_hash[:12]}_p{page}_c{index}"`.

**Update semantics:** when a file is overwritten at the same S3 key, the new bytes produce a new `doc_hash`. The old chunks (keyed under the old `doc_hash`) remain unless explicitly deleted. This is the critical gap: **overwrite does not auto-delete old vectors.**

**Mitigation:** before POSTing new chunks, the handler issues a `DELETE /vectors?doc_hash_prefix=<old_hash_prefix>` to the FastAPI service. To know the old hash, the backend must track `source_key → doc_hash` mappings, or the Lambda must query the backend for existing vectors by `source` metadata before ingest. The simpler operational model: the FastAPI service handles upsert-by-`source` internally, deleting all chunks where `metadata.source == key` before inserting the new batch.

### Delete (S3 `ObjectRemoved`)

S3 emits `ObjectRemoved:*` on DELETE, or `DeleteMarkerCreated` for versioned buckets. The handler:

1. Extracts `bucket` and `key` from the event.
2. **Cannot** compute `doc_hash`, because the file is gone.
3. POSTs `DELETE /vectors?source=<key>` to FastAPI. The backend deletes all vectors whose `metadata.source` matches the key.

**Limitation:** if the backend stores vectors from multiple versions of the same key (because update didn't clean old ones), this deletes all of them. That is correct for a full document deletion.

**Permission note:** `s3:ObjectRemoved:*` notifications fire for explicit deletes, not lifecycle-rule deletions or failed operations. Lifecycle expiry needs its own subscription: add `s3:LifecycleExpiration:*` (`Delete` and `DeleteMarkerCreated`) to the notification config, and keep a periodic reconciliation job (list vector-store `source` values, diff against S3 keys, purge orphans) as a backstop, because notifications are at-least-once and can arrive out of order or be missed. The handler currently logs and ignores any event name that doesn't start with `ObjectCreated` or `ObjectRemoved`, so it needs a branch for `LifecycleExpiration:*` that calls `_handle_removed`.

---

## Revised `src/pipeline/lambda_handler.py`

_The code block here was empty; the code is in `src/pipeline/lambda_handler.py`._

---

## FastAPI endpoint contract (backend assumption)

The Lambda above assumes the FastAPI service implements:

| Method | Path | Behaviour |
| --- | --- | --- |
| `POST` | `/ingest` | Upsert vectors by `doc_id`. Existing `doc_id` is replaced. (Actual body is `{"docs": [...], "prune_source_key"?, "total_chunks"?}`; the handler sends a bare list.) |
| `DELETE` | `/vectors?source=<key>` | Delete all vectors where `metadata.source == key`. |

The `_delete_by_source` call before ingest is what makes **update** correct: it removes the old version's chunks before the new ones land. Without it, an overwritten document leaves both old and new embeddings in the index, and retrieval returns stale content.

**Implementation note for pgvector:** `DELETE FROM embeddings WHERE metadata->>'source' = %s` is a full table scan without an index on the `source` key. Create a GIN index on `metadata` or a B-tree on `(metadata->>'source')` if ingest volume is non-trivial. _Correction: in the repo the table is `search_docs`, the delete is `DELETE FROM search_docs WHERE source_key = %s`, and `search_docs_source_idx` (a B-tree on `source_key`) already exists, so this delete is indexed._

---

## Event source mapping configuration

The S3 → Lambda notification must be configured for both event families:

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

**Warning from AWS docs:** if the Lambda writes back to the same bucket that triggers it, an infinite loop occurs. This handler writes to FastAPI (not S3), so there is no loop. If a future version writes derived artefacts to S3, use a separate bucket or a key-prefix filter.

---

## Cost estimate per 100 documents (README section): estimate, not measured

Assumptions (state these explicitly in the README):

- **Document size:** 5 pages each, about 2,500 characters per page → 12,500 chars per doc.
- **Chunks per doc:** about 50 chunks (250 chars per chunk with overlap).
- **Embedding model:** local `sentence-transformers` (no per-token API charge). If using a managed model, add the embedding cost separately.
- **PII detection:** Presidio local (no per-request API charge).
- **Compute:** Lambda 1024 MB, about 30 s per document (parse + redact + chunk + POST).

### Lambda cost

| Component | Calculation | Cost (100 docs) |
| --- | --- | --- |
| Requests | 100 invocations × $0.20 / 1M | $0.00002 |
| Compute | 100 × 30 s × 1 GB × $0.0000166667 / GB-s | **$0.050** |
| **Lambda subtotal** | | **~$0.05** |

Lambda free tier: 400,000 GB-s + 1M requests per month. At 100 docs, both are well within the free tier; the $0.05 is the marginal cost after the free tier.

### S3 cost

| Component | Calculation | Cost (100 docs) |
| --- | --- | --- |
| GET (download) | 100 × $0.0004 / 1,000 | $0.00004 |
| Storage (5 MB × 100) | negligible | ~$0.00 |
| **S3 subtotal** | | **~$0.00** |

S3 DELETE requests are free.

### Comprehend PII (if used instead of Presidio)

If the pipeline used Comprehend's PII detection API instead of local Presidio: 100 docs × 12,500 chars = 1,250,000 chars. At the tier-2 rate of $0.000002 per unit (550-character units):

- Units: 1,250,000 / 550 ≈ 2,273 units
- Cost: 2,273 × $0.000002 ≈ **$0.0045**

**Comprehend redaction** (returning redacted text, not just detection) is $0.0001 per unit: ≈ **$0.23** for 100 docs.

> **Correction (7 Dec 2026):** the two Comprehend figures above look wrong. AWS's Comprehend pricing page meters PII detection in units of 100 characters at $0.0001 per unit for the first tier (US East list price; eu-north-1 availability and price not checked), not 550-character units at $0.000002. "Redaction" is the same detect-PII call plus your own offset replacement, not a separate $0.0001 rate. On this note's assumptions (100 docs × 12,500 chars = 1,250,000 chars = 12,500 units), detection costs about **$1.25** per 100 docs (about $125 at 10,000 docs a month), not $0.0045. The Presidio + Lambda ~$0.05 is plain arithmetic (100 × 30 s × 1 GB × $0.0000166667) at an x86 list price; the 30 s per document and 50 chunks per document were assumed, not measured.

### Total per 100 documents

| Path | Cost |
| --- | --- |
| **Local Presidio + Lambda** | **~$0.05** |
| **Comprehend detection + Lambda** | ~$0.06 (superseded: about $1.30, see correction) |
| **Comprehend redaction + Lambda** | ~$0.28 (superseded: same call as detection, about $1.30) |

**At scale (10,000 docs a month):** ~$5.00 with Presidio, ~$28 with Comprehend redaction _(superseded: about $130 with Comprehend, per the correction)_. The local path is cheaper but requires bundling Presidio + the spaCy model into the Lambda package (or a container image), which adds cold-start latency and package size.

---

## Self-check

**Why does update require an explicit delete, while add does not?**

S3 `ObjectCreated` fires on overwrite just as it does on first upload, and the event carries no indication of whether the key existed before. The Lambda cannot distinguish a "new document" from a "replacement document" without querying prior state. If the handler only upserts new chunks by `doc_id`, the old chunks (keyed under the old `doc_hash`) persist because their `doc_id`s differ. Retrieval then returns both old and new content for the same source. The `_delete_by_source` call before ingest is the only way to guarantee that an overwrite leaves exactly one version of the document in the index. The trade-off is a brief window where the document is absent from the index between delete and re-ingest: acceptable for most ingestion pipelines, but not for strict zero-downtime requirements. A shadow-index swap (write to `v2`, flip the alias) would eliminate the gap at the cost of doubled storage during re-ingest.

---

## Known limitations and next steps

- [ ] **Lifecycle-rule deletions:** S3 `ObjectRemoved` notifications do not fire for lifecycle expiry. Subscribe to `s3:LifecycleExpiration:*` as well (the handler needs a branch for it), and keep a scheduled reconciliation job that lists vector-store sources and diffs them against S3 keys, purging orphans, as a backstop.
- [ ] **Delete-by-source scalability:** _(partly resolved: `source_key` is already indexed in `search_docs`; revisit at scale.)_ A full scan of `metadata->>'source'` would be O(n).
- [ ] **Partial failure in batch POST:** if batch 3 of 5 fails, batches 1 and 2 are already in the index. The handler re-raises, S3 retries the whole event, and `_delete_by_source` runs again before re-ingest: idempotent, but wasteful. Once the backend returns per-item status, retry only the failed chunks.
- [ ] **HTML / plain text support:** Day 37's `parse_html` is not wired into the Lambda. Dispatch on the `key` suffix.
- [ ] **`doc_hash` collision on update:** two different files that extract identical text (impossible with raw-byte hashing, but possible if parsing changes) would share `doc_id`s. Raw-byte hashing prevents this today; document the invariant.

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
