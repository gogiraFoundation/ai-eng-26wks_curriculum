# src/pipeline/lambda_handler.py
"""AWS Lambda handler for S3 ingestion lifecycle: add/update/delete."""

import json
import os
from pathlib import Path
from urllib.parse import unquote_plus

import boto3
import requests
from pypdf import PdfReader

from src.chunking.chunking import recursive_chunking
from src.pii.redactor import redact_pii
from src.parsing.parse import compute_doc_hash

s3_client = boto3.client("s3")

API_BASE = os.environ.get("FASTAPI_BASE_URL")
if not API_BASE:
    raise RuntimeError("FASTAPI_BASE_URL environment variable is required")

CHUNK_SIZE = 260
CHUNK_OVERLAP = 40
POST_BATCH_SIZE = 100
HTTP_TIMEOUT = 30


def _handle_created(bucket: str, key: str) -> int:
    """Parse, redact, chunk, and upsert a new or updated object."""
    download_path = f"/tmp/{Path(key).name}"
    try:
        s3_client.download_file(bucket, key, download_path)
        doc_hash = compute_doc_hash(Path(download_path))

        reader = PdfReader(download_path)
        if reader.is_encrypted:
            raise ValueError(f"Encrypted PDF: {key}")

        payload = []
        for page_num, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if not text:
                continue
            redacted = redact_pii(text)
            chunks = recursive_chunking(
                redacted, chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP
            )
            for chunk in chunks:
                payload.append({
                    "doc_id": f"{doc_hash[:12]}_p{page_num}_c{chunk.index}",
                    "content": chunk.text,
                    "category": "s3_event_document",
                    "source_key": key,
                    "chunk_index": chunk.index,
                    "metadata": {
                        "source": key,
                        "doc_hash": doc_hash,
                        "page": page_num,
                        "chunk_index": chunk.index,
                    },
                })

        if not payload:
            print(f"No content extracted from {key}; skipping ingest")
            return 0

        # Purge old versions for this source before upserting new chunks
        _delete_by_source(key)

        for start in range(0, len(payload), POST_BATCH_SIZE):
            batch = payload[start:start + POST_BATCH_SIZE]
            # search_api.IngestRequest expects {"docs": [...]}, not a bare list.
            resp = requests.post(
                f"{API_BASE}/ingest",
                json={"docs": batch},
                timeout=HTTP_TIMEOUT,
            )
            resp.raise_for_status()

        print(f"Ingested {len(payload)} chunks for s3://{bucket}/{key}")
        return len(payload)

    finally:
        try:
            os.remove(download_path)
        except FileNotFoundError:
            pass


def _handle_removed(bucket: str, key: str) -> None:
    """Purge all vectors associated with a deleted S3 object."""
    _delete_by_source(key)
    print(f"Purged vectors for deleted s3://{bucket}/{key}")


def _delete_by_source(key: str) -> None:
    """Issue delete request to FastAPI backend for vectors matching source key."""
    resp = requests.delete(
        f"{API_BASE}/vectors",
        params={"source": key},
        timeout=HTTP_TIMEOUT,
    )
    resp.raise_for_status()


def lambda_handler(event, context):
    """Lambda entry point for S3 event notifications."""
    results = {"created": 0, "removed": 0, "failed": 0}

    for record in event.get("Records", []):
        event_name = record.get("eventName", "")
        bucket = record["s3"]["bucket"]["name"]
        # S3 event keys are URL-encoded (spaces as + / %20).
        key = unquote_plus(record["s3"]["object"]["key"])

        try:
            if event_name.startswith("ObjectCreated"):
                results["created"] += 1
                _handle_created(bucket, key)
            elif event_name.startswith("ObjectRemoved"):
                results["removed"] += 1
                _handle_removed(bucket, key)
            else:
                print(f"Ignoring event {event_name}")
        except Exception as exc:
            results["failed"] += 1
            print(f"Failed {event_name} for s3://{bucket}/{key}: {exc}")
            raise  # Let S3 event source mapping trigger retry

    return results