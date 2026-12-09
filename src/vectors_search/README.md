# Vector search (Week 5)

**Status (7 Dec 2026):** local only (Postgres 17 + pgvector in Docker on port 5433). Nothing deployed, no `search-v0.1` tag.

## Files

- `ann_benchmark.py`: Day 31. Exact scan vs HNSW vs IVFFlat on 50,000 synthetic 384-d vectors. Results and caveats: `notes/week05/day_31/day31_notes.md`.
- `hybrid_filtered_search.py`: Day 32. JSONB-filtered HNSW search and dense + keyword search fused with RRF, on 6 demo chunks.
- `search_api.py`: Day 34. FastAPI service with `POST /ingest`, `DELETE /vectors?source=`, `POST /search` (dense, exact-scan or hybrid) and `GET /health`; table `search_docs`, HNSW index on `vector_ip_ops`.
- `eval_recall.py`: Day 34. Recall@5 and MRR over 20 queries on 300 rows. Its `/ingest` call posts a bare list and needs updating to `{"docs": [...]}`.
- `test_search.py`: small script that queries `/search` and prints the chunks.

## Run

```bash
bash scripts/week05/up-pgvector.sh
bash scripts/week05/run-search-api.sh   # port 8001
# or: docker compose up -d pgvector
#      python -m uvicorn src.vectors_search.search_api:app --port 8001
```

See the Day 30–34 notes for results; the Day 34 note currently has two result tables that disagree.
