# eval/ask_eval.py
"""Day 51 abstain/false-abstain calibration harness.

Runs the 104-query answerable set and the 10-query unanswerable set
through /ask, joins responses with the JSON log by X-Request-ID, and
prints the benchmark table with per-stage attribution.

Usage::

    # Start the app with threshold disabled for calibration:
    MIN_RETRIEVAL_SCORE=0.0 uvicorn src.app.app:app --port 8000 \\
        > /tmp/ask_calib.log 2>&1 &

    python -m eval.ask_eval \\
        --endpoint http://127.0.0.1:8000/ask \\
        --answerable eval/queries.json \\
        --unanswerable eval/unanswerable_10.jsonl \\
        --log /tmp/ask_calib.log

Stage attribution
-----------------
Each response's ``X-Request-ID`` header is joined to the JSON log to
classify the request:

``1a``      empty retrieval     — ``ask_request_empty_retrieval``
``1b``      below threshold     — ``ask_request_below_threshold``
``2``       model refused       — ``ask_request_complete`` with
                                   ``cited_chunk_count == 0``
``answer``  normal answer

The log **must** be reloaded after queries run — reading it once at
startup captures only pre-existing entries and all new requests fall
through to ``unknown``. That was the original bug. ``run_split`` now
reloads the log after its queries complete.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import requests

FALLBACK = "I cannot answer this based on the provided context."


def load_queries(path: str, kind: str) -> list[dict[str, Any]]:
    """Load queries from JSON (answerable) or JSONL (unanswerable)."""
    p = Path(path)
    if kind == "answerable":
        data = json.loads(p.read_text())
        return [
            {
                "id": f"ans_{i:03d}",
                "query": q["query"],
                "category": q.get("category", "unknown"),
                "relevant_ids": q.get("relevant_ids") or [],
                "is_unanswerable": False,
            }
            for i, q in enumerate(data, 1)
        ]
    elif kind == "unanswerable":
        return [
            {
                "id": q.get("id", f"unans_{i:02d}"),
                "query": q["query"],
                "category": "unanswerable",
                "relevant_ids": q.get("relevant_ids") or [],
                "expected_stage": q.get("expected_stage"),
                "is_unanswerable": True,
            }
            for i, q in enumerate(
                [
                    json.loads(line)
                    for line in p.read_text().splitlines()
                    if line.strip()
                ],
                1,
            )
        ]
    raise ValueError(f"Unknown kind: {kind}")


def load_log_events(path: str | None) -> dict[str, dict[str, Any]]:
    """Parse the JSON log, keyed by request_id → merged event dict.

    Multiple events per request_id (start, below_threshold, complete,
    validation) are merged into one dict. Stage attribution is derived
    from the last stage-setting event:

    * ``ask_request_below_threshold``    → stage "1b"
    * ``ask_request_empty_retrieval``    → stage "1a"
    * ``ask_request_complete`` with ``cited_chunk_count == 0`` → "2"
    * ``ask_request_complete`` otherwise → "answer"

    Order-independent: each event sets its stage unconditionally, so a
    ``below_threshold`` event late in the file still wins over an earlier
    ``complete`` (which wouldn't fire on the below-threshold path anyway).

    Returns an empty dict if the path is None or the file is missing.
    """
    events: dict[str, dict[str, Any]] = {}
    if not path:
        return events
    log_path = Path(path)
    if not log_path.is_file():
        return events

    for line in log_path.read_text().splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        rid = record.get("request_id")
        if not rid:
            continue
        merged = events.setdefault(rid, {})
        for key, value in record.items():
            if key not in merged:
                merged[key] = value
        event = record.get("event")
        if event == "ask_request_empty_retrieval":
            merged["stage"] = "1a"
        elif event == "ask_request_below_threshold":
            merged["stage"] = "1b"
        elif event == "ask_request_complete":
            if record.get("cited_chunk_count") == 0:
                merged["stage"] = "2"
            else:
                merged.setdefault("stage", "answer")
        # answer_citation_validation does not touch stage
    return events


def query_once(
    endpoint: str, query: str, top_k: int = 5, timeout: float = 90.0
) -> tuple[dict[str, Any], str | None]:
    """POST one query. Returns (response_json, X-Request-ID header or None)."""
    r = requests.post(
        endpoint,
        json={"query": query, "top_k": top_k},
        timeout=timeout,
    )
    r.raise_for_status()
    return r.json(), r.headers.get("X-Request-ID")


def classify(
    query: dict[str, Any],
    response: dict[str, Any],
    log_event: dict[str, Any] | None,
) -> dict[str, Any]:
    """Compute abstain flag and stage for one query."""
    is_abstain = response.get("answer", "").strip() == FALLBACK
    stage = None
    if log_event:
        stage = log_event.get("stage")
    if stage is None:
        # No log attribution. Distinguish "we know it answered" from "we
        # can't tell which stage refused".
        stage = "unknown" if is_abstain else "answer"
    return {
        **query,
        "is_abstain": is_abstain,
        "stage": stage,
        "top_score": log_event.get("top_score") if log_event else None,
        "threshold": log_event.get("threshold") if log_event else None,
        "passed_gate_count": (
            log_event.get("passed_gate_count") if log_event else None
        ),
        "retrieved_count": (
            log_event.get("retrieved_count") if log_event else None
        ),
        "cited_chunk_count": len(response.get("cited_chunks", [])),
        "citation_integrity_passed": (
            log_event.get("citation_integrity_passed") if log_event else None
        ),
    }


def run_split(
    endpoint: str,
    queries: list[dict[str, Any]],
    log_path: str | None,
) -> list[dict[str, Any]]:
    """Run all queries in one split, then reload the log and classify.

    **Reloading the log after the queries is essential.** Reading it once
    before the loop captures only pre-existing entries, so every new
    request's X-Request-ID has no matching log record and stage
    attribution falls through to ``unknown``. That was the original bug
    — the stage column showed ``unknown`` for every abstain, hiding
    whether the score gate or the model refused.

    This is the split's own log view, so the returned results are
    independent of splits that ran before it.
    """
    raw: list[tuple[dict[str, Any], dict[str, Any], str | None]] = []
    total = len(queries)

    # Phase 1: send queries. Capture (query, response, request_id).
    for i, q in enumerate(queries, 1):
        try:
            resp, req_id = query_once(endpoint, q["query"])
        except Exception as exc:
            print(f"  [{i:3d}/{total}] {q['id']:10s} ERROR: {exc}")
            raw.append((q, {}, None))
            continue
        raw.append((q, resp, req_id))

    # Phase 2: reload the log now that all queries have completed. This
    # is the fix for stage attribution — the file has new lines since
    # the split started.
    log_events = load_log_events(log_path)

    # Phase 3: classify and print.
    results: list[dict[str, Any]] = []
    for q, resp, req_id in raw:
        log_event = log_events.get(req_id) if req_id else None
        result = classify(q, resp, log_event)
        results.append(result)
        if result.get("is_abstain") is None:
            continue  # error case, already printed
        marker = "ABSTAIN" if result["is_abstain"] else "answer"
        stage = result["stage"]
        print(
            f"  {q['id']:10s} {q['category']:17s} "
            f"{marker:8s} stage={stage}"
        )
    return results


def summarise_split(
    results: list[dict[str, Any]], split_name: str
) -> dict[str, Any]:
    """Compute abstain rate, stage breakdown, and per-category counts."""
    n = len(results)
    abstains = sum(1 for r in results if r.get("is_abstain") is True)

    by_stage: dict[str, int] = defaultdict(int)
    for r in results:
        if r.get("is_abstain") is True:
            by_stage[r.get("stage") or "unknown"] += 1
        elif r.get("is_abstain") is False:
            by_stage["answer"] += 1

    by_category: dict[str, dict[str, int]] = defaultdict(
        lambda: {"n": 0, "abstain": 0}
    )
    for r in results:
        cat = r["category"]
        by_category[cat]["n"] += 1
        if r.get("is_abstain") is True:
            by_category[cat]["abstain"] += 1

    # Effective threshold — first non-null value in results
    threshold = None
    for r in results:
        if r.get("threshold") is not None:
            threshold = r["threshold"]
            break

    return {
        "split": split_name,
        "n": n,
        "abstains": abstains,
        "rate": abstains / n if n else 0.0,
        "by_stage": dict(by_stage),
        "by_category": dict(by_category),
        "threshold": threshold,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--endpoint", default="http://127.0.0.1:8000/ask")
    ap.add_argument("--answerable", default="eval/queries.json")
    ap.add_argument("--unanswerable", default="eval/unanswerable_10.jsonl")
    ap.add_argument(
        "--log",
        default=None,
        help="JSON log path for stage attribution (optional)",
    )
    ap.add_argument(
        "--out",
        default=None,
        help="Write per-query results as JSONL to this path",
    )
    args = ap.parse_args()

    answerable = load_queries(args.answerable, "answerable")
    unanswerable = load_queries(args.unanswerable, "unanswerable")

    print(f"=== Unanswerable ({len(unanswerable)}) ===")
    unans_results = run_split(args.endpoint, unanswerable, args.log)
    print(f"\n=== Answerable ({len(answerable)}) ===")
    ans_results = run_split(args.endpoint, answerable, args.log)

    unans_summary = summarise_split(unans_results, "unanswerable")
    ans_summary = summarise_split(ans_results, "answerable")

    threshold = ans_summary.get("threshold") or unans_summary.get(
        "threshold"
    )
    print("\n" + "=" * 72)
    print(
        f"BENCHMARK TABLE"
        + (f"  (threshold={threshold})" if threshold is not None else "")
    )
    print("=" * 72)
    print(f"{'Split':<22s} {'N':>4s} {'Abstain':>8s} {'Rate':>8s}  Target")
    print("-" * 72)
    print(
        f"{'Unanswerable':<22s} {unans_summary['n']:>4d} "
        f"{unans_summary['abstains']:>8d} "
        f"{unans_summary['rate']:>7.1%}  >=80%"
    )
    print(
        f"{'Answerable':<22s} {ans_summary['n']:>4d} "
        f"{ans_summary['abstains']:>8d} "
        f"{ans_summary['rate']:>7.1%}  <=5%"
    )
    vc = ans_summary["by_category"].get("version_conflict", {})
    if vc:
        print(
            f"{'Version-conflict':<22s} {vc['n']:>4d} "
            f"{vc['abstain']:>8d} "
            f"{(vc['abstain']/vc['n'] if vc['n'] else 0):>7.1%}  inspect"
        )

    print("\n" + "=" * 72)
    print("UNANSWERABLE STAGE BREAKDOWN")
    print("=" * 72)
    stage = unans_summary["by_stage"]
    for key in ("1a", "1b", "2", "answer", "unknown"):
        if key in stage:
            print(f"  stage {key:<10s}: {stage[key]}")

    # Expected vs actual stage for the unanswerable set. Each query in
    # unanswerable_10.jsonl carries an ``expected_stage`` field ("model"
    # for queries that should reach the model and be refused there;
    # "score_gate" for queries that should be filtered by the gate).
    # Map to internal stage codes:
    #   expected "model"      → actual "2"
    #   expected "score_gate" → actual "1b"
    expected_map = {"model": "2", "score_gate": "1b"}
    mismatches: list[tuple[str, str, str]] = []
    for r in unans_results:
        exp = r.get("expected_stage")
        if exp and r.get("is_abstain") is True:
            exp_code = expected_map.get(exp)
            if exp_code and r.get("stage") != exp_code:
                mismatches.append(
                    (r["id"], exp_code, r.get("stage") or "unknown")
                )
    if mismatches:
        print(
            "\n  Expected-vs-actual stage mismatches "
            f"({len(mismatches)}):"
        )
        for rid, exp, act in mismatches:
            print(f"    {rid}: expected {exp}, got {act}")

    print("\n" + "=" * 72)
    print("ANSWERABLE PER-CATEGORY")
    print("=" * 72)
    print(f"{'Category':<20s} {'N':>4s} {'Abstain':>8s} {'Rate':>8s}")
    for cat, stats in sorted(ans_summary["by_category"].items()):
        rate = stats["abstain"] / stats["n"] if stats["n"] else 0
        flag = "  <-- check" if rate > 0.05 else ""
        print(
            f"{cat:<20s} {stats['n']:>4d} {stats['abstain']:>8d} "
            f"{rate:>7.1%}{flag}"
        )

    if args.out:
        out = Path(args.out)
        with out.open("w") as f:
            for r in unans_results + ans_results:
                f.write(json.dumps(r, default=str) + "\n")
        print(f"\nWrote {out}")


if __name__ == "__main__":
    main()