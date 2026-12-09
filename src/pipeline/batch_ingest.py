# src/pipeline/batch_ingest.py
"""Batch chunking and ingestion script with PII redaction and FastAPI vector sync."""

import json
from pathlib import Path
import requests
from chunking.chunking import recursive_chunking
from pii.redactor import redact_pii  # Day 38 PII redaction


def batch_ingest(jsonl_path: Path, endpoint: str, batch_size: int = 50) -> None:
    if not jsonl_path.exists():
        print(f"Error: Parsed file not found at {jsonl_path}. Run parser first.")
        return

    documents_to_ingest = []
    
    print(f"Reading, redacting PII, and chunking documents from {jsonl_path}...")
    with open(jsonl_path, "r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, start=1):
            record = json.loads(line)
            raw_text = record.get("text", "")
            if not raw_text.strip():
                continue

            # Apply PII redaction before chunking and embedding
            redacted_text = redact_pii(raw_text)

            # Run recursive structure-aware chunking on the scrubbed text
            chunks = recursive_chunking(redacted_text, chunk_size=260, chunk_overlap=40)

            for chunk in chunks:
                doc_id = f"{record['doc_hash'][:12]}_sec{chunk.index}"
                source_key = record.get("source")

                metadata = {
                    "source": source_key,
                    "page": record.get("page"),
                    "section": record.get("section"),
                    "doc_hash": record.get("doc_hash"),
                    "chunk_index": chunk.index
                }

                documents_to_ingest.append({
                    "doc_id": doc_id,
                    "content": chunk.text,
                    "category": "parsed_document",
                    "source_key": source_key,
                    "chunk_index": chunk.index,
                    "metadata": metadata,
                })

    print(f"Generated {len(documents_to_ingest)} redacted chunks. Ingesting into FastAPI...")

    for i in range(0, len(documents_to_ingest), batch_size):
        batch = documents_to_ingest[i:i + batch_size]
        # search_api.IngestRequest expects {"docs": [...]}, not a bare list.
        response = requests.post(endpoint, json={"docs": batch})
        
        if response.status_code == 200:
            batch_num = (i // batch_size) + 1
            print(f"  [Batch {batch_num}] Successfully ingested {len(batch)} chunks.")
        else:
            print(f"  [Error] Batch failed with status {response.status_code}: {response.text}")
            break

    print("Batch ingestion with PII redaction complete!")


if __name__ == "__main__":
    jsonl_file = Path("artifacts/parsed.jsonl")
    ingest_endpoint = "http://127.0.0.1:8001/ingest"
    batch_ingest(jsonl_file, ingest_endpoint)