# Day 32: Managed Vector Store Options on AWS

**Time budget:** 75 minutes  
**Deliverable:** `docs/adr-002-vector-store.md`  
**Cost warning:** Reading and writing only; do not provision anything today.

---

## Why This Day Exists

Yesterday you stood up a local pgvector store. Today you answer the next question: *if this goes to production on AWS, what do we point it at?*

You will compare **managed vector store options** and record a decision for Project 1. The default is **local pgvector** (free, already working). You pick **one managed option** as the comparison and justify it in an ADR.

---

## 1. Read the Managed Options (25 min)

### Amazon S3 Vectors

https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors.html

Note:

- **Cost model:** pay-per-use (storage, per-API-call and per-TB-scanned charges). No idle cluster.
- **Scale:** up to about 2 billion vectors per index.
- **Filtering:** key-value metadata (string, number, bool, list), not SQL.
- **Latency:** sub-second for infrequent queries, about 100 ms for frequent ones.
- **Operational burden:** zero infrastructure; you create a vector bucket and an index.
- **Limits:** batch writes (not instant), top-K capped, no native BM25/hybrid inside S3 Vectors itself. **Correction (7 Dec 2026):** the "no native BM25/hybrid" part is stale. S3 Vectors now supports BM25 full-text and hybrid (RRF) search on `ENHANCED` indexes (AWS announcement, 16 Nov 2026). Check the current limits page.
- **Bedrock KB:** supported as a vector store.

### OpenSearch Serverless (vector search collections)

The AWS doc URL in the original task returns 404. Use these instead:

- Product page: https://aws.amazon.com/opensearch-service/serverless-vector-database/
- Pricing (the important page): https://aws.amazon.com/opensearch-service/pricing/

Note:

- **Cost model:** OCU-hours. Older collections had a 2-OCU minimum (about $700 a month idle). **NextGen** collections scale to zero but have a roughly 10-minute idle billing tail.
- **Scale:** very large; high QPS.
- **Filtering:** rich (metadata, aggregations, faceted search).
- **Operational burden:** low, but more setup than S3 Vectors (collection, policies and index).
- **Bedrock KB:** supported.

### Region Check: `eu-north-1` (Stockholm)

| Service | Available in `eu-north-1`? |
| --- | --- |
| S3 Vectors | **Yes** (endpoint `s3vectors.eu-north-1.api.aws`) |
| OpenSearch Serverless | Yes |
| Aurora PostgreSQL | Yes |

Confirm in the AWS console region selector before you commit to a store. **Do not** create a collection or cluster to test availability: check the region dropdown or the service's "Supported Regions" page.

---

## 2. Read Aurora PostgreSQL as a Vector DB (25 min)

https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/AuroraPostgreSQL.VectorDB.html

Focus on:

- `CREATE EXTENSION vector`: the same pgvector extension you already run locally.
- HNSW index with `vector_cosine_ops`: the same index type from Day 31.
- How Aurora backs a **Bedrock Knowledge Base** (reading only; Bedrock access has worked since about Day 6, but a hands-on KB setup would create a vector store that bills while idle, so skip it today).
- **Cost model:** Aurora Serverless v2 ACU-hours, or provisioned instance-hours. Billed whether queried or not.

If you want a retrieval flow today, reuse **yesterday's local pgvector** and your local embeddings. The point of this section is to see that moving from local to Aurora is a connection-string change, not a rewrite.

---

## 3. Write the ADR (25 min)

Create `docs/adr-002-vector-store.md` with this structure:
