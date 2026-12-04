# ADR-002: Vector Store Selection for Project 1

* **Status:** Accepted
* **Date:** 2026-12-04
* **Deciders:** Engineering Team
* **Technical Story:** Day 32 — Evaluating Managed AWS Vector Stores vs. Local `pgvector`

---

## Context and Problem Statement

Project 1 requires a vector store capable of indexing document chunks, performing dense similarity search (and optional metadata/hybrid filtering), and scaling cleanly from local development to AWS (`eu-north-1`). 

Currently, AWS Bedrock access is blocked in our environment, and we must avoid provisioning idle cloud clusters (such as Classic OpenSearch Serverless OCUs or provisioned Aurora instances) that incur ongoing hourly charges during development. We need to choose a primary vector store for Project 1 and establish a clear comparison against a managed AWS alternative for future production deployment.

---

## Decision Outcome

**Chosen Option:** **Local PostgreSQL + `pgvector` (Docker)** for Project 1 development and MVP.  
**Managed Comparison Option:** **Amazon S3 Vectors** (`eu-north-1`) as the primary managed target when migrating off local infrastructure.

### Rationale
1. **Zero Cloud Cost & Zero Idle Billing:** Local `pgvector` runs inside Docker on Apple Silicon at $0/month, completely avoiding idle compute charges while Bedrock access is restricted.
2. **Relational + Vector Unification:** `pgvector` stores embeddings (`vector` / `halfvec`) alongside relational metadata and `tsvector` full-text columns in a single ACID-compliant database, eliminating dual-write sync issues.
3. **Clean Migration Path:**
   * If Project 1 remains an infrequent-query, cost-sensitive RAG workload in `eu-north-1`, migrating embeddings to **Amazon S3 Vectors** preserves a pure pay-per-use cost model with zero cluster management.
   * If Project 1 later requires managed relational SQL or direct Bedrock Knowledge Base integration without changing query semantics, the schema maps 1:1 to **Amazon Aurora PostgreSQL (`pgvector`)**.

---

## Comparison: Local `pgvector` vs. Managed AWS Options (`eu-north-1`)

*(Note: All three managed AWS services below are confirmed available in `eu-north-1`.)*

| Evaluation Criteria | Local `pgvector` (Chosen) | Amazon S3 Vectors (Primary Managed Comparison) | Amazon OpenSearch Serverless (NextGen Vector) | Amazon Aurora PostgreSQL (`pgvector`) |
| :--- | :--- | :--- | :--- | :--- |
| **Region (`eu-north-1`)** | Local (MacBook Air Docker) | Available (`s3vectors.eu-north-1.api.aws`) | Available (`eu-north-1`) | Available (`eu-north-1`) |
| **Cost Model** | **$0** (uses local RAM/disk). | **Pure pay-as-you-go** (storage per GB + API write/query requests; zero idle compute cost). | **Usage-based OCUs** (NextGen scales compute/memory to zero when idle; charges for active indexing/search OCUs + GB-month storage). | **Provisioned instance hours or ACUs** (Aurora Serverless v2 has a minimum ACU floor that charges while idle) + I/O + storage. |
| **Scale & Latency** | **Up to ~1M vectors** comfortably in local RAM; **<1–3 ms** query latency with HNSW (measured 0.33–2.33 ms at 50K rows). | **Up to 2 billion vectors per index** (10,000 indexes/bucket); **~100 ms** (frequent queries) to **sub-second** (infrequent queries). | **Billions of vectors**; **<10–50 ms** low-latency, high-QPS search with default **32x compression** and GPU index builds. | **Tens of millions of vectors** (32 TB table limit); **<5–15 ms** query latency depending on instance RAM and `maintenance_work_mem`. |
| **Filtering & Hybrid Search** | **Full SQL `WHERE` clauses**, `JSONB` GIN indexes, B-tree filters, iterative HNSW scans, and Postgres `tsvector` full-text hybrid search. | **Key-value metadata filtering** (string, number, boolean, list) + built-in **BM25 full-text & hybrid search** on string metadata fields. | **Full OpenSearch DSL**: complex boolean filters, `geo_distance`, range aggregations, nested fields, and BM25 + k-NN hybrid queries. | **Full SQL `WHERE` clauses**, `JSONB` `custom_metadata` GIN indexes, relational `JOIN`s, and `tsvector` hybrid search. |
| **Operational Burden** | **Low–Moderate (Manual):** Developer manages Docker container, HNSW tuning (`m`, `ef_construction`, `ef_search`), and `VACUUM`/`REINDEX`. | **Minimal (Serverless API):** No clusters, shards, or index parameters to provision; automatic background index optimization and strong write consistency. | **Low (Managed Serverless):** Auto-scales workers and handles index optimization; requires IAM/network/encryption policies and 5s `refresh_interval` awareness. | **Moderate (Managed DB):** Requires DB cluster sizing, Secrets Manager credentials, RDS Data API setup, `maintenance_work_mem` tuning, and `VACUUM` upkeep. |

---

## Consequences

### Positive
* Immediate local iteration on chunking, embedding models, and HNSW/IVFFlat parameter tuning with zero AWS spend.
* Full SQL expressiveness for metadata filtering and hybrid retrieval during Project 1 prototyping.
* Clear graduation path to **Amazon S3 Vectors** in `eu-north-1` for low-cost production storage without idle OCU/instance bills.

### Negative / Trade-offs
* **No Bedrock Knowledge Base Sync:** Local `pgvector` cannot natively plug into Amazon Bedrock Knowledge Bases without custom ingestion scripts (acceptable while Bedrock is blocked).
* **Hardware Ceiling:** Local MacBook Air RAM caps practical HNSW index size (~100 MB per 50K 384d vectors), requiring quantization (`halfvec` / binary) or migration to S3 Vectors if Project 1 scales past ~1M chunks.

---

## References
* [Amazon S3 Vectors User Guide](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors.html)
* [Amazon OpenSearch Serverless Vector Search Collections](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/serverless-vector-search.html)
* [Using Aurora PostgreSQL as a Knowledge Base for Amazon Bedrock](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/AuroraPostgreSQL.VectorDB.html)
