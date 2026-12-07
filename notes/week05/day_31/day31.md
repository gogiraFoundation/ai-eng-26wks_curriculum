### Day 31: ANN indexes: HNSW and IVF | (Wednesday 25 November)

### Topic: **approximate nearest neighbour indexes: HNSW and IVF**. 

### Time Budget:  75 minutes. (Everything today is local, so Bedrock isn't needed.)

### Read: 

    1. **25 minutes:** Read Pinecone's free article [Hierarchical Navigable Small Worlds (HNSW)](https://www.pinecone.io/learn/series/faiss/hnsw/), then skim the [HNSW paper abstract](https://arxiv.org/abs/1603.09320).
    2. **35 minutes:** Run Postgres with [pgvector](https://github.com/pgvector/pgvector) in Docker, load your embeddings, create an HNSW index, and try a few values of `m` (how many neighbours each node keeps) and `ef_search` (how widely a query searches). You can reuse yesterday's vectors; add more documents if you need 1,000 for the benchmark. If Docker isn't on your Mac, `brew install --cask docker` or use Postgres.app, then install pgvector.
    3. **15 minutes:** Note the recall versus latency trade-off. pgvector also has an IVFFlat index, so you can contrast that with HNSW in the same note if you have time.

### Deliverable is a benchmark script that compares exact search with HNSW on latency and recall@10 (how many of the exact top 10 neighbours HNSW also returns) for 1,000 documents.

> **Status (7 Dec 2026):** done at 50,000 synthetic rows instead of 1,000 (`src/vectors_search/ann_benchmark.py`). Results and caveats are in `day31_notes.md`.

**Check yourself:** What do `m` and `ef_search` trade off in HNSW?
• m (Max connections per node): Trades index memory usage and build time for recall and graph navigability. Higher m gives each vector more "friends" per layer, preventing the search from getting stuck in dead ends, but it linearly increases RAM/storage footprint and slows down index creation.
• ef_search (Dynamic candidate list size at query time): Trades query latency (speed) for recall (accuracy). Because it is set at query time (SET hnsw.ef_search = ...) rather than build time, it requires zero extra memory—it simply forces the graph traversal to explore more candidate paths before stopping.
(Bonus contrast with IVFFlat: HNSW builds slower and uses much more RAM than IVFFlat, but delivers significantly faster query speeds and higher recall without needing a separate k-means training step before inserting data)