"""Bedrock Knowledge Base retriever.

Adapts the AWS Bedrock Agent Runtime ``retrieve`` API to the project's shared
``(query, top_k) -> list[str]`` interface, so it can be passed directly to
``make_hybrid_retriever`` alongside BM25 and dense retrievers.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

import boto3

logger = logging.getLogger(__name__)

_KB_ID_ENV = "BEDROCK_KB_ID"
_REGION_ENVS = ("AWS_REGION", "AWS_DEFAULT_REGION")

__all__ = ["BedrockKBRetriever", "load_s3_uri_map"]


# ---------------------------------------------------------------------------
# S3-URI -> doc_id mapping loader
# ---------------------------------------------------------------------------

def load_s3_uri_map(path: str | Path) -> dict[str, str]:
    """Load an S3-URI → ``core_N`` mapping produced by
    ``export_core_docs.py --map-results``.

    Accepts three shapes so we don't have to care which the export script
    emits today:

      * ``{"s3://bucket/key": "core_42", ...}``  (plain uri → id)
      * ``[{"s3_uri": "...", "doc_id": "..."}, ...]``  (list of records)
      * ``{"core_42": {"s3_uri": "..."}, ...}``  (inverted, id → record)

    Raises:
        FileNotFoundError: path does not exist.
        ValueError: JSON shape is unrecognised.
    """
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"S3-URI map not found: {p}")
    raw = json.loads(p.read_text())

    if isinstance(raw, list):
        return {
            str(r["s3_uri"]): str(r["doc_id"])
            for r in raw
            if "s3_uri" in r and "doc_id" in r
        }

    if isinstance(raw, dict):
        if not raw:
            return {}
        first_val = next(iter(raw.values()))
        if isinstance(first_val, dict) and "s3_uri" in first_val:
            # inverted shape: {doc_id: {"s3_uri": ...}}
            return {str(v["s3_uri"]): str(k) for k, v in raw.items() if "s3_uri" in v}
        # plain shape: {s3_uri: doc_id}
        return {str(k): str(v) for k, v in raw.items()}

    raise ValueError(f"Unrecognised S3-URI map shape in {p}: {type(raw).__name__}")


# ---------------------------------------------------------------------------
# Retriever
# ---------------------------------------------------------------------------

class BedrockKBRetriever:
    """Retriever backed by an AWS Bedrock Knowledge Base.

    Exposes the same ``retrieve(query, top_k) -> list[str]`` interface as
    ``BM25Retriever``. ``retrieve_with_scores`` is available for callers that
    need the underlying Bedrock similarity scores (for debugging only — those
    scores are **not** calibrated against dense cosine similarity, so do not
    feed them into weighted-RRF alongside dense scores without rescaling).

    Args:
        knowledge_base_id: KB to query. Falls back to ``$BEDROCK_KB_ID``.
        region_name: AWS region. Falls back to ``$AWS_REGION``, then
            ``$AWS_DEFAULT_REGION``; if unset, boto3's own resolution chain is
            used.
        s3_uri_map: Mapping from S3 URI (or basename) to canonical doc id.
            Required for results that don't carry ``doc_id`` metadata —
            without it, unmapped results are dropped with a warning.
        region_client: Pre-built ``bedrock-agent-runtime`` client. Pass a
            stub in tests; in production this should be ``None``.
    """

    def __init__(
        self,
        knowledge_base_id: str | None = None,
        region_name: str | None = None,
        s3_uri_map: dict[str, str] | None = None,
        region_client=None,
    ):
        kb_id = knowledge_base_id or os.environ.get(_KB_ID_ENV)
        if not kb_id:
            raise EnvironmentError(
                f"Bedrock knowledge base id not set: pass knowledge_base_id= "
                f"or export {_KB_ID_ENV}"
            )
        self.knowledge_base_id: str = kb_id
        self.region_name: str | None = (
            region_name
            or os.environ.get(_REGION_ENVS[0])
            or os.environ.get(_REGION_ENVS[1])
        )
        self.s3_uri_map: dict[str, str] = dict(s3_uri_map or {})

        # Reverse lookup by basename, for URIs we don't match exactly
        # (e.g. map keys are relative paths, Bedrock returns full S3 URIs).
        self._basename_map: dict[str, str] = {}
        for uri, doc_id in self.s3_uri_map.items():
            base = uri.rsplit("/", 1)[-1]
            if base:
                self._basename_map.setdefault(base, doc_id)

        self._client = region_client or boto3.client(
            "bedrock-agent-runtime", region_name=self.region_name
        )

    # -- convenience ------------------------------------------------------

    @classmethod
    def from_mapping_file(
        cls, path: str | Path, **kwargs
    ) -> "BedrockKBRetriever":
        """Build a retriever whose S3-URI map is loaded from disk."""
        return cls(s3_uri_map=load_s3_uri_map(path), **kwargs)

    def __len__(self) -> int:
        return len(self.s3_uri_map)

    # -- primary interface ------------------------------------------------

    def retrieve(self, query: str, top_k: int = 10) -> list[str]:
        """Return up to ``top_k`` canonical doc IDs, best first."""
        return [doc_id for doc_id, _ in self.retrieve_with_scores(query, top_k)]

    def retrieve_with_scores(
        self, query: str, top_k: int = 10
    ) -> list[tuple[str, float]]:
        """Return ``(doc_id, score)`` pairs, best first, deduplicated.

        Deduplication matters: a single source doc split into several chunks
        comes back as multiple retrieval results. Keeping every chunk would
        triple the doc's RRF contribution versus a doc split into one chunk.
        We keep the best-scoring chunk per doc and re-sort by score.
        """
        if top_k <= 0 or not query.strip():
            return []

        resp = self._client.retrieve(
            knowledgeBaseId=self.knowledge_base_id,
            retrievalQuery={"text": query},
            retrievalConfiguration={
                "vectorSearchConfiguration": {"numberOfResults": top_k}
            },
        )

        best: dict[str, float] = {}
        for item in resp.get("retrievalResults", []):
            doc_id = self._extract_doc_id(item)
            if doc_id is None:
                continue
            score = float(item.get("score", 0.0))
            prev = best.get(doc_id)
            if prev is None or score > prev:
                best[doc_id] = score

        ordered = sorted(best.items(), key=lambda kv: (-kv[1], kv[0]))
        return ordered[:top_k]

    # -- id resolution ----------------------------------------------------

    def _extract_doc_id(self, item: dict) -> str | None:
        """Resolve a Bedrock retrieval item to a canonical ``core_N`` id.

        Order of preference:
          1. ``metadata["doc_id"]`` — set by the exporter, authoritative.
          2. Exact S3 URI match in ``s3_uri_map``.
          3. Basename match in ``s3_uri_map`` (handles relative-path keys).

        Returns ``None`` (and logs) if none of the above resolves.
        """
        metadata = item.get("metadata") or {}
        if "doc_id" in metadata:
            return str(metadata["doc_id"])

        s3_uri = ((item.get("location") or {}).get("s3Location") or {}).get("uri", "")
        if not s3_uri:
            logger.warning("Bedrock result has no s3Location.uri; dropping: %r", item)
            return None

        if not self.s3_uri_map:
            logger.warning(
                "Bedrock result has no doc_id metadata and no s3_uri_map was "
                "provided; dropping %s",
                s3_uri,
            )
            return None

        doc_id = self.s3_uri_map.get(s3_uri)
        if doc_id is not None:
            return doc_id

        base = s3_uri.rsplit("/", 1)[-1]
        doc_id = self._basename_map.get(base)
        if doc_id is not None:
            return doc_id

        logger.warning(
            "Could not map S3 URI %r to a doc_id (tried %d keys); dropping result",
            s3_uri,
            len(self.s3_uri_map),
        )
        return None


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class _StubClient:
    """Minimal boto3 stub: returns a fixed ``retrievalResults`` payload."""

    def __init__(self, results):
        self._results = results
        self.last_call: dict | None = None

    def retrieve(self, **kwargs):
        self.last_call = kwargs
        return {"retrievalResults": self._results}


def test_bedrock_dedups_by_doc_id():
    stub = _StubClient(
        [
            {"metadata": {"doc_id": "core_42"}, "score": 0.40},
            {"metadata": {"doc_id": "core_43"}, "score": 0.55},
            {"metadata": {"doc_id": "core_42"}, "score": 0.90},  # best chunk
        ]
    )
    r = BedrockKBRetriever(knowledge_base_id="kb", region_client=stub)
    assert r.retrieve("q", top_k=5) == ["core_42", "core_43"]
    scored = r.retrieve_with_scores("q", top_k=5)
    assert scored[0] == ("core_42", 0.90)


def test_bedrock_falls_back_to_s3_uri_map():
    stub = _StubClient(
        [
            {"location": {"s3Location": {"uri": "s3://b/docs/core_42.md"}}, "score": 0.5},
        ]
    )
    r = BedrockKBRetriever(
        knowledge_base_id="kb",
        s3_uri_map={"s3://b/docs/core_42.md": "core_42"},
        region_client=stub,
    )
    assert r.retrieve("q", top_k=1) == ["core_42"]


def test_bedrock_basename_fallback():
    stub = _StubClient(
        [
            {"location": {"s3Location": {"uri": "s3://b/path/to/core_42.md"}}, "score": 0.5},
        ]
    )
    r = BedrockKBRetriever(
        knowledge_base_id="kb",
        s3_uri_map={"core_42.md": "core_42"},  # relative key
        region_client=stub,
    )
    assert r.retrieve("q", top_k=1) == ["core_42"]


def test_bedrock_short_circuits_on_blank_query():
    stub = _StubClient([{"metadata": {"doc_id": "core_42"}, "score": 0.9}])
    r = BedrockKBRetriever(knowledge_base_id="kb", region_client=stub)
    assert r.retrieve("   ", top_k=5) == []
    assert stub.last_call is None  # never hit the API


def test_bedrock_missing_kb_id_raises(monkeypatch):
    monkeypatch.delenv("BEDROCK_KB_ID", raising=False)
    try:
        BedrockKBRetriever()
    except EnvironmentError as e:
        assert "BEDROCK_KB_ID" in str(e)
        return
    raise AssertionError("expected EnvironmentError")