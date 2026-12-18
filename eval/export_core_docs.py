#!/usr/bin/env python3
"""Export CORE_DOCS to files that a Bedrock Knowledge Base can ingest from S3.

Location: eval/export_core_docs.py

For every document it writes two files into the output folder:

    <doc_id>.txt                    the document text
    <doc_id>.txt.metadata.json      Bedrock sidecar metadata for that file

Sidecar shape (Bedrock "simplified" metadata format, stored for filtering and
not added to the embedding, so results are comparable with the local evals):

    {"metadataAttributes": {"doc_id": "core_21", "category": "energy",
                            "domain": "energy", "type": "report",
                            "hard_case": "near_duplicate", "lang": "en"}}

Values are plain strings. Reference: AWS docs "Connect to Amazon S3 for your
knowledge base", section "Document metadata fields".

Usage:
    python eval/export_core_docs.py                          # 123 docs -> data/core_docs_export/
    python eval/export_core_docs.py --include-distractors    # + 280 distractors = 403 docs
    python eval/export_core_docs.py --ext md --out /tmp/kb

Afterwards (NOT run by this script) upload with:
    aws s3 sync <out> s3://<bucket>/<prefix> --profile agent-toolkit

Mapping Bedrock Retrieve results back to doc_id
----------------------------------------------
Each Retrieve result has ``location.s3Location.uri`` (for example
``s3://bucket/prefix/core_21.txt``) and, when the sidecar was ingested, a
``metadata`` object. ``doc_id_from_retrieve_result`` tries the metadata first
and falls back to the file name, so results can be scored like the other
retrievers. Two ways to use it:

    python eval/export_core_docs.py --map-results retrieve.json
        prints the ranked doc_ids for each query stored in a saved Retrieve
        response (a single response, or a list of them).

    from export_core_docs import map_retrieve_results
    ranked_ids = map_retrieve_results(response)   # list[str], best first
        then pass a function wrapping this to retrieval_eval.evaluate_retriever.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = REPO_ROOT / "data" / "core_docs_export"
AWS_PROFILE = "agent-toolkit"
SIDECAR_SUFFIX = ".metadata.json"
SIDECAR_MAX_BYTES = 10 * 1024  # Bedrock limit per metadata file
DISTRACTOR_COUNT = 280


# ---------------------------------------------------------------------------
# Corpus
# ---------------------------------------------------------------------------

def load_docs(include_distractors: bool = False) -> list[dict]:
    """CORE_DOCS from eval_recall.py, optionally followed by the 280 distractors."""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from src.vectors_search.eval_recall import CORE_DOCS, generate_distractors

    docs = list(CORE_DOCS)
    if include_distractors:
        docs.extend(generate_distractors(DISTRACTOR_COUNT))
    return docs


def doc_tags(doc: dict) -> dict[str, str]:
    """Filterable tags for one doc. Original docs only carry ``category``."""
    meta = doc.get("metadata") or {}
    category = str(doc.get("category", "general"))
    default_hard = "distractor" if category == "distractor" else "plain"
    return {
        "doc_id": str(doc["doc_id"]),
        "category": category,
        "domain": str(meta.get("domain", category)),
        "type": str(meta.get("type", "snippet")),
        "hard_case": str(meta.get("hard_case", default_hard)),
        "lang": str(meta.get("lang", "en")),
    }


def build_sidecar(doc: dict) -> dict:
    """Bedrock sidecar in the simplified format: {"metadataAttributes": {str: str}}."""
    return {"metadataAttributes": doc_tags(doc)}


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

_SAFE_ID = re.compile(r"^[A-Za-z0-9._-]+$")


def export_docs(docs: Sequence[dict], out_dir: Path, ext: str = "txt") -> int:
    """Write <doc_id>.<ext> and <doc_id>.<ext>.metadata.json for each doc.

    Returns the number of documents written. Existing files with the same
    names are overwritten; other files in ``out_dir`` are left alone.
    """
    ext = ext.lstrip(".")
    out_dir.mkdir(parents=True, exist_ok=True)
    seen: set[str] = set()
    for doc in docs:
        doc_id = str(doc["doc_id"])
        if not _SAFE_ID.match(doc_id):
            raise ValueError(f"doc_id is not a safe file name: {doc_id!r}")
        if doc_id in seen:
            raise ValueError(f"duplicate doc_id: {doc_id!r}")
        seen.add(doc_id)

        content = str(doc.get("content", "")).strip()
        if not content:
            raise ValueError(f"empty content for {doc_id!r}")

        (out_dir / f"{doc_id}.{ext}").write_text(content + "\n", encoding="utf-8")

        sidecar = json.dumps(build_sidecar(doc), ensure_ascii=False, indent=2) + "\n"
        if len(sidecar.encode("utf-8")) > SIDECAR_MAX_BYTES:
            raise ValueError(f"metadata sidecar for {doc_id!r} exceeds 10 KB")
        (out_dir / f"{doc_id}.{ext}{SIDECAR_SUFFIX}").write_text(sidecar, encoding="utf-8")
    return len(seen)


# ---------------------------------------------------------------------------
# Map Bedrock Retrieve results back to doc_id
# ---------------------------------------------------------------------------

def _stem_of_uri(uri: str) -> str:
    name = uri.rstrip("/").rsplit("/", 1)[-1]
    return name.split(".", 1)[0]


def doc_id_from_retrieve_result(result: dict) -> str | None:
    """Return the doc_id for one KnowledgeBaseRetrievalResult, or None."""
    value: Any = (result.get("metadata") or {}).get("doc_id")
    if isinstance(value, dict):  # typed form, e.g. {"value": {"stringValue": ...}}
        value = (value.get("value") or {}).get("stringValue")
    if isinstance(value, str) and value:
        return value

    location = result.get("location") or {}
    uri = (location.get("s3Location") or {}).get("uri") or location.get("uri")
    if isinstance(uri, str) and uri:
        return _stem_of_uri(uri) or None
    return None


def map_retrieve_results(response: dict) -> list[str]:
    """Ranked doc_ids from one Retrieve response (de-duplicated, best first).

    Chunks of the same document collapse to one id. Results that cannot be
    mapped are skipped.
    """
    ids: list[str] = []
    for result in response.get("retrievalResults", []):
        doc_id = doc_id_from_retrieve_result(result)
        if doc_id is not None and doc_id not in ids:
            ids.append(doc_id)
    return ids


def map_saved_responses(payload: Any) -> list[tuple[str | None, list[str]]]:
    """Accept one Retrieve response or a list of {"query": ..., "response": ...} items."""
    if isinstance(payload, dict) and "retrievalResults" in payload:
        return [(None, map_retrieve_results(payload))]
    items: Iterable[Any] = payload if isinstance(payload, list) else []
    mapped: list[tuple[str | None, list[str]]] = []
    for item in items:
        if isinstance(item, dict):
            body = item.get("response", item)
            mapped.append((item.get("query"), map_retrieve_results(body)))
    return mapped


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _display_path(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export CORE_DOCS to Bedrock Knowledge Base files (.txt/.md + sidecar metadata)."
    )
    parser.add_argument(
        "--out", type=Path, default=DEFAULT_OUT,
        help=f"Output folder (default: {_display_path(DEFAULT_OUT)}, gitignored).",
    )
    parser.add_argument(
        "--include-distractors", action="store_true",
        help=f"Also export the {DISTRACTOR_COUNT} generated distractors.",
    )
    parser.add_argument("--ext", choices=("txt", "md"), default="txt", help="Document file extension.")
    parser.add_argument(
        "--map-results", type=Path, default=None, metavar="RETRIEVE_JSON",
        help="Map a saved Bedrock Retrieve response (JSON) back to doc_ids instead of exporting.",
    )
    args = parser.parse_args(argv)

    if args.map_results is not None:
        payload = json.loads(args.map_results.read_text(encoding="utf-8"))
        for query, ids in map_saved_responses(payload):
            print(f"{query or '(query)'}\t{json.dumps(ids)}")
        return 0

    docs = load_docs(args.include_distractors)
    written = export_docs(docs, args.out, args.ext)
    files = [p for p in args.out.iterdir() if p.is_file()]
    n_side = sum(1 for p in files if p.name.endswith(SIDECAR_SUFFIX))
    n_data = len(files) - n_side

    print(
        f"Exported {written} documents to {_display_path(args.out)} "
        f"(folder holds {n_data} .{args.ext} files + {n_side} sidecar files)"
    )
    shown = _display_path(args.out)
    print("\nUpload to S3 (not run by this script; replace <bucket>/<prefix>):")
    print(f"  aws s3 sync {shown} s3://<bucket>/<prefix> --profile {AWS_PROFILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
