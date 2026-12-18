#!/usr/bin/env python3
"""List queries where the gold doc is not ranked #1, per retriever."""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import category_breakdown as cb

CATS = {"version_conflict", "cross_lingual", "near_duplicate", "exact_id", "multi_hop"}
eval_set = json.loads((cb.EVAL_DIR / "queries.json").read_text())

def gold(item):
    v = item["relevant_ids"]
    return {str(x) for x in v} if isinstance(v, (list, tuple, set)) else {str(v)}

retrievers = cb.build_retrievers(["bm25", "dense", "hybrid"], with_distractors=True)

for name, fn in retrievers.items():
    print(f"== {name} ==")
    for idx, item in enumerate(eval_set):
        if item.get("category") not in CATS:
            continue
        g = gold(item)
        top = [str(d) for d in fn(item["query"], 10)]
        rank = next((i + 1 for i, d in enumerate(top) if d in g), None)
        if rank != 1:
            print(f"[{item['category']}] #{idx} rank={rank or '>10'}")
            print(f"   q:     {item['query'][:90]}")
            print(f"   gold:  {sorted(g)}")
            print(f"   top-1: {top[0]}")
    print()