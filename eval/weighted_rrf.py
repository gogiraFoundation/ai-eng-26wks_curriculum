#!/usr/bin/env python3
"""Sweep BM25 weight in weighted RRF; print MRR for the problem categories."""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import category_breakdown as cb

cb.R.RECALL_KS = (5, 10)
eval_set = json.loads((cb.EVAL_DIR / "queries.json").read_text())
base = cb.build_retrievers(["bm25", "dense"], with_distractors=True)

def wrrf(w_bm25, k_rrf=60, depth=50):
    def retrieve(q, top_k):
        scores = {}
        for w, fn in ((w_bm25, base["bm25"]), (1.0, base["dense"])):
            for rank, d in enumerate(fn(q, depth), start=1):
                scores[d] = scores.get(d, 0.0) + w / (k_rrf + rank)
        return [d for d, _ in sorted(scores.items(), key=lambda kv: -kv[1])][:top_k]
    return retrieve

SHOW = ["overall", "exact_id", "near_duplicate", "multi_hop",
        "cross_lingual", "paraphrase", "negation"]
print(f"{'bm25 weight':<12}" + "".join(f"{c:>15}" for c in SHOW))
for w in (1.0, 1.5, 2.0, 3.0):
    rows = {label: m["MRR"] for label, _, m in cb.breakdown(eval_set, wrrf(w), k=5)}
    print(f"{w:<12}" + "".join(f"{rows[c]:>15.3f}" for c in SHOW))