"""AWS Lambda handler for event-driven S3 ingestion, PII redaction, and chunking."""

import json
import os
from pathlib import Path

import boto3
import requests
from pypdf import PdfReader

from chunking.chunking import recursive_chunking
from pii.redactor import redact_pii
from parsing.parse import compute_doc_hash  # Day 37 utility

s3_client = boto3.client("s3")

API_ENDPOINT = os.environ.get("FASTAPI_INGEST_ENDPOINT")
if not API_ENDPOINT:
    raise RuntimeError("FASTAPI_INGEST_ENDPOINT environment variable is required")

CHUNK_SIZE = 260
CHUNK_OVERLAP = 40
POST_BATCH_SIZE = 100
POST_TIMEOUT_SECONDS = 30


def _extract_pdf_pages(path: str) -> list[tuple[int, str]]:
    """Return (page_number, text) for each non-empty page."""
    reader = PdfReader(path)
    if reader.is_encrypted:
        raise ValueError(f"Encrypted PDF not supported: {path}")

    pages = []
    for page_num, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            pages.append((page_num, text))
    return pages


def _build_payload(
    pages: list[tuple[int, str]],
    doc_hash: str,
    source_key: str,
) -> list[dict]:
    """Redact, chunk, and attach metadata for each page."""
    payload = []
    for page_num, page_text in pages:
        redacted = redact_pii(page_text)
        chunks = recursive_chunking(
            redacted,
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
        )
        for chunk in chunks:
            payload.append({
                "doc_id": f"{doc_hash[:12]}_p{page_num}_c{chunk.index}",
                "content": chunk.text,
                "category": "s3_event_document",
                "metadata": {
                    "source": source_key,
                    "doc_hash": doc_hash,
                    "page": page_num,
                    "chunk_index": chunk.index,
                },
            })
    return payload


def _post_in_batches(payload: list[dict]) -> None:
    """POST payload to FastAPI in bounded batches; raise on failure."""
    for start in range(0, len(payload), POST_BATCH_SIZE):
        batch = payload[start:start + POST_BATCH_SIZE]
        response = requests.post(
            API_ENDPOINT,
            json=batch,
            timeout=POST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()


def lambda_handler(event, context):
    records = event.get("Records", [])
    processed = 0
    failed = 0

    for record in records:
        bucket = record["s3"]["bucket"]["name"]
        key = record["s3"]["object"]["key"]
        download_path = f"/tmp/{Path(key).name}"

        print(f"Processing s3://{bucket}/{key}")

        try:
            s3_client.download_file(bucket, key, download_path)

            doc_hash = compute_doc_hash(Path(download_path))
            pages = _extract_pdf_pages(download_path)

            if not pages:
                print(f"Skipping empty document: {key}")
                processed += 1
                continue

            payload = _build_payload(pages, doc_hash, key)
            _post_in_batches(payload)

            print(f"Ingested {len(payload)} chunks for s3://{bucket}/{key}")
            processed += 1

        except Exception as exc:
            # Let Lambda retry via event source mapping by re-raising.
            # (Adjust if you prefer to record DLQ and return success.)
            failed += 1
            print(f"Failed processing s3://{bucket}/{key}: {exc}")
            raise

        finally:
            try:
                os.remove(download_path)
            except FileNotFoundError:
                pass

    return {"status": "success", "processed": processed, "failed": failed}