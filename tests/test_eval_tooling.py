"""Lightweight tests for eval/export_core_docs.py and eval/category_breakdown.py (no models, no AWS)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "eval"))

import category_breakdown as cb  # noqa: E402
import export_core_docs as ex  # noqa: E402


# ---------------------------------------------------------------- export

def test_export_writes_one_doc_and_one_sidecar_per_core_doc(tmp_path):
    docs = ex.load_docs()
    assert ex.export_docs(docs, tmp_path) == len(docs) == 123
    data = [p for p in tmp_path.iterdir() if not p.name.endswith(ex.SIDECAR_SUFFIX)]
    sidecars = [p for p in tmp_path.iterdir() if p.name.endswith(ex.SIDECAR_SUFFIX)]
    assert len(data) == len(sidecars) == 123


def test_sidecar_shape_and_types(tmp_path):
    ex.export_docs(ex.load_docs(), tmp_path)
    sidecar = json.loads((tmp_path / "core_21.txt.metadata.json").read_text(encoding="utf-8"))
    attrs = sidecar["metadataAttributes"]
    assert set(attrs) == {"doc_id", "category", "domain", "type", "hard_case", "lang"}
    assert attrs["doc_id"] == "core_21"
    assert all(isinstance(v, (str, int, float, bool)) for v in attrs.values())
    assert (tmp_path / "core_21.txt").stat().st_size > 0


def test_export_with_distractors_is_403(tmp_path):
    assert ex.export_docs(ex.load_docs(include_distractors=True), tmp_path) == 403


def test_map_retrieve_results_prefers_metadata_then_uri():
    response = {
        "retrievalResults": [
            {"location": {"type": "S3", "s3Location": {"uri": "s3://b/p/core_21.txt"}}},
            {"location": {"s3Location": {"uri": "s3://b/p/core_44.txt"}}, "metadata": {"doc_id": "core_44"}},
            {"location": {"s3Location": {"uri": "s3://b/p/core_21.txt"}}},
        ]
    }
    assert ex.map_retrieve_results(response) == ["core_21", "core_44"]


# ---------------------------------------------------------------- breakdown

def _eval_set():
    return json.loads((REPO_ROOT / "eval" / "queries.json").read_text(encoding="utf-8"))


def test_every_query_has_a_known_category():
    cats = {q.get("category") for q in _eval_set()}
    assert None not in cats
    assert "baseline" in cats
    assert len(_eval_set()) == 104


def test_bm25_breakdown_metrics_are_in_unit_range():
    docs = cb.load_corpus(with_distractors=False)
    from lexical_search import BM25Retriever, make_bm25_fn

    fn = make_bm25_fn(BM25Retriever(docs))
    rows = cb.breakdown(_eval_set(), fn, k=5)
    assert rows[0][0] == "overall"
    assert sum(n for label, n, _ in rows[1:]) == len(_eval_set())
    for _, _, metrics in rows:
        for value in metrics.values():
            assert 0.0 <= value <= 1.0


def test_k_must_be_positive():
    with pytest.raises(SystemExit):
        cb.main(["--k", "0"])
