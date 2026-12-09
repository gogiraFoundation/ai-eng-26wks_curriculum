# ADR-002: Vector Store Selection for Project 1

* **Status:** Accepted
* **Date:** 2026-12-04
* **Deciders:** Engineering Team
* **Technical Story:** Day 32 — Evaluating Managed AWS Vector Stores vs. Local `pgvector`

> **Status / Correction (7 Dec 2026):** This ADR said Bedrock was blocked. That is stale: `Error 002` cleared around Day 6 and Weeks 3–4 used Nova on Bedrock, so the decision below does not depend on Bedrock being unavailable. The "$0" wording is now "no cloud charge" (a local Mac still costs hardware and power). The 0.33–2.33 ms latency range comes from the Day 31 run, whose 2.33 ms value is a suspect duplicate and whose recall at those settings was 0.18–0.88 (see `notes/week05/day_31/day31_notes.md`). The S3 Vectors hybrid-search claim below is correct as of AWS's 16 Nov 2026 announcement (needs an `ENHANCED` index).

---

## Context and Problem Statement

Project 1 requires a vector store capable of indexing document chunks, performing dense similarity search (and optional metadata/hybrid filtering), and scaling cleanly from local development to AWS (`eu-north-1`). 

Bedrock access was blocked early in the plan (`Error 002`) but works now, and we must avoid provisioning idle cloud clusters (such as Classic OpenSearch Serverless OCUs or provisioned Aurora instances) that incur ongoing hourly charges during development. We need to choose a primary vector store for Project 1 and establish a clear comparison against a managed AWS alternative for future production deployment.

---

## Decision Outcome

**Chosen Option:** **Local PostgreSQL + `pgvector` (Docker)** for Project 1 development and MVP.  
**Managed Comparison Option:** **Amazon S3 Vectors** (`eu-north-1`) as the primary managed target when migrating off local infrastructure.

### Rationale
1. **Zero Cloud Cost & Zero Idle Billing:** Local `pgvector` runs inside Docker on Apple Silicon with no cloud charge (it uses local hardware and power), completely avoiding idle compute charges.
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
| **Cost Model** | **No cloud charge** (uses local RAM/disk). | **Pure pay-as-you-go** (storage per GB + API write/query requests; zero idle compute cost). | **Usage-based OCUs** (NextGen scales compute/memory to zero when idle; charges for active indexing/search OCUs + GB-month storage). | **Provisioned instance hours or ACUs** (Aurora Serverless v2 has a minimum ACU floor that charges while idle) + I/O + storage. |
| **Scale & Latency** | **Up to ~1M vectors** comfortably in local RAM (not measured; the benchmark stopped at 50K rows); **<1–3 ms** query latency with HNSW (measured 0.33–2.33 ms at 50K rows, with recall@10 of only 0.18–0.88 at those settings). | **Up to 2 billion vectors per index** (10,000 indexes/bucket); **~100 ms** (frequent queries) to **sub-second** (infrequent queries). | **Billions of vectors**; **<10–50 ms** low-latency, high-QPS search with default **32x compression** and GPU index builds. | **Tens of millions of vectors** (32 TB table limit); **<5–15 ms** query latency depending on instance RAM and `maintenance_work_mem`. |
| **Filtering & Hybrid Search** | **Full SQL `WHERE` clauses**, `JSONB` GIN indexes, B-tree filters, iterative HNSW scans, and Postgres `tsvector` full-text hybrid search. | **Key-value metadata filtering** (string, number, boolean, list) + built-in **BM25 full-text & hybrid search** on string metadata fields (needs an `ENHANCED` index). | **Full OpenSearch DSL**: complex boolean filters, `geo_distance`, range aggregations, nested fields, and BM25 + k-NN hybrid queries. | **Full SQL `WHERE` clauses**, `JSONB` `custom_metadata` GIN indexes, relational `JOIN`s, and `tsvector` hybrid search. |
| **Operational Burden** | **Low–Moderate (Manual):** Developer manages Docker container, HNSW tuning (`m`, `ef_construction`, `ef_search`), and `VACUUM`/`REINDEX`. | **Minimal (Serverless API):** No clusters, shards, or index parameters to provision; automatic background index optimization and strong write consistency. | **Low (Managed Serverless):** Auto-scales workers and handles index optimization; requires IAM/network/encryption policies and 5s `refresh_interval` awareness. | **Moderate (Managed DB):** Requires DB cluster sizing, Secrets Manager credentials, RDS Data API setup, `maintenance_work_mem` tuning, and `VACUUM` upkeep. |

---

## Consequences

### Positive
* Immediate local iteration on chunking, embedding models, and HNSW/IVFFlat parameter tuning with zero AWS spend.
* Full SQL expressiveness for metadata filtering and hybrid retrieval during Project 1 prototyping.
* Clear graduation path to **Amazon S3 Vectors** in `eu-north-1` for low-cost production storage without idle OCU/instance bills.

### Negative / Trade-offs
* **No Bedrock Knowledge Base Sync:** Local `pgvector` cannot natively plug into Amazon Bedrock Knowledge Bases without custom ingestion scripts (acceptable for local development).
* **Hardware Ceiling:** Local MacBook Air RAM caps practical HNSW index size (~100 MB per 50K 384d vectors), requiring quantization (`halfvec` / binary) or migration to S3 Vectors if Project 1 scales past ~1M chunks.

---

## References
* [Amazon S3 Vectors User Guide](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors.html)
* [Amazon OpenSearch Serverless Vector Search Collections](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/serverless-vector-search.html)
* [Using Aurora PostgreSQL as a Knowledge Base for Amazon Bedrock](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/AuroraPostgreSQL.VectorDB.html)
