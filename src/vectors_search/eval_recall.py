# src/vectors_search/eval_recall.py
"""Automated evaluation harness for measuring Recall@5 and MRR against the search API."""

import argparse
import requests

# 20 Core Knowledge Base Documents (Ground Truth targets)
CORE_DOCS = [
    {"doc_id": "core_1", "content": "Amazon S3 Vectors stores up to 2 billion vectors per index with pay-as-you-go pricing in eu-north-1.", "category": "aws", "metadata": {"id": 1}},
    {"doc_id": "core_2", "content": "Postgres pgvector supports HNSW indexing, halfvec quantization, and iterative index scans for filtered queries.", "category": "database", "metadata": {"id": 2}},
    {"doc_id": "core_3", "content": "OpenSearch Serverless NextGen collections provide 32x vector compression and sub-50ms latency.", "category": "aws", "metadata": {"id": 3}},
    {"doc_id": "core_4", "content": "Aurora PostgreSQL integrates directly with Amazon Bedrock Knowledge Bases using RDS Data API.", "category": "database", "metadata": {"id": 4}},
    {"doc_id": "core_5", "content": "Error code ERR-9042 occurs when HNSW maintenance_work_mem is exceeded during parallel index builds.", "category": "troubleshooting", "metadata": {"id": 5}},
    {"doc_id": "core_6", "content": "IVFFlat divides vectors into Voronoi cells using k-means clustering and requires tuning probes at query time.", "category": "database", "metadata": {"id": 6}},
    {"doc_id": "core_7", "content": "Hierarchical Navigable Small World graphs use multi-layer skip lists for fast logarithmic routing.", "category": "algorithms", "metadata": {"id": 7}},
    {"doc_id": "core_8", "content": "Cosine similarity measures the cosine of the angle between two normalized embedding vectors.", "category": "math", "metadata": {"id": 8}},
    {"doc_id": "core_9", "content": "Matryoshka representation learning allows truncating embedding dimensions to save vector storage size.", "category": "embeddings", "metadata": {"id": 9}},
    {"doc_id": "core_10", "content": "Asymmetric search matches short user queries against longer document passages in retrieval pipelines.", "category": "retrieval", "metadata": {"id": 10}},
    {"doc_id": "core_11", "content": "Apple Silicon Macs accelerate local Hugging Face transformer inference via unified memory and MPS.", "category": "hardware", "metadata": {"id": 11}},
    {"doc_id": "core_12", "content": "Chunking splits long documents into smaller segments before generating vector embeddings.", "category": "preprocessing", "metadata": {"id": 12}},
    {"doc_id": "core_13", "content": "Reciprocal Rank Fusion combines dense semantic search and sparse keyword BM25 results without score normalization.", "category": "hybrid", "metadata": {"id": 13}},
    {"doc_id": "core_14", "content": "Cross-encoders score query-document pairs jointly for higher reranking accuracy at the cost of latency.", "category": "reranking", "metadata": {"id": 14}},
    {"doc_id": "core_15", "content": "Tokenization breaks raw text into subword units before neural network processing in transformer models.", "category": "nlp", "metadata": {"id": 15}},
    {"doc_id": "core_16", "content": "Vector normalization scales embeddings to unit length so dot product equals cosine similarity.", "category": "math", "metadata": {"id": 16}},
    {"doc_id": "core_17", "content": "Batch processing speeds up embedding generation for large document collections on local hardware.", "category": "performance", "metadata": {"id": 17}},
    {"doc_id": "core_18", "content": "Docker containers isolate PostgreSQL and pgvector runtimes for consistent local development.", "category": "devops", "metadata": {"id": 18}},
    {"doc_id": "core_19", "content": "Strict order iterative scans in pgvector ensure metadata filters do not starve HNSW result candidates.", "category": "database", "metadata": {"id": 19}},
    {"doc_id": "core_20", "content": "MTEB leaderboard evaluates embedding models across retrieval, clustering, classification, and reranking tasks.", "category": "benchmarks", "metadata": {"id": 20}},
]

# 20 Evaluation queries mapped to their expected target doc_id
EVAL_QUERIES = [
    {"query": "How do I store cheap serverless vectors in eu-north-1?", "target_id": "core_1"},
    {"query": "Does pgvector support HNSW indexes and iterative scans?", "target_id": "core_2"},
    {"query": "OpenSearch Serverless compression ratio and latency", "target_id": "core_3"},
    {"query": "Aurora PostgreSQL Bedrock Knowledge Base integration", "target_id": "core_4"},
    {"query": "What causes error code ERR-9042 during index builds?", "target_id": "core_5"},
    {"query": "How does IVFFlat partitioning work with Voronoi cells?", "target_id": "core_6"},
    {"query": "Explain HNSW multi-layer skip graph routing", "target_id": "core_7"},
    {"query": "How is cosine similarity calculated on unit vectors?", "target_id": "core_8"},
    {"query": "Truncating embedding dimensions with Matryoshka learning", "target_id": "core_9"},
    {"query": "Asymmetric search matching queries to document passages", "target_id": "core_10"},
    {"query": "Running local transformers on Apple Silicon unified memory", "target_id": "core_11"},
    {"query": "Best practices for document chunking in RAG pipelines", "target_id": "core_12"},
    {"query": "Combining dense and sparse search with Reciprocal Rank Fusion", "target_id": "core_13"},
    {"query": "Why use cross-encoders for reranking search results?", "target_id": "core_14"},
    {"query": "How does text tokenization work in transformer models?", "target_id": "core_15"},
    {"query": "Why normalize vectors for dot product similarity?", "target_id": "core_16"},
    {"query": "Speeding up batch embedding generation", "target_id": "core_17"},
    {"query": "Running PostgreSQL pgvector inside Docker containers", "target_id": "core_18"},
    {"query": "How do strict order scans prevent filter starvation in HNSW?", "target_id": "core_19"},
    {"query": "Evaluating models on the MTEB retrieval leaderboard", "target_id": "core_20"},
]


def generate_distractors(n=280):
    distractors = []
    topics = ["Python programming", "Cloud architecture", "Machine learning", "Web development", "Database administration"]
    for i in range(n):
        topic = topics[i % len(topics)]
        distractors.append({
            "doc_id": f"distractor_{i+1}",
            "content": f"This is distractor document number {i+1} discussing general concepts in {topic} and software engineering best practices.",
            "category": "distractor",
            "metadata": {"id": 1000 + i}
        })
    return distractors


def run_evaluation(endpoint: str):
    print("--- 1. INGESTING DATA (20 Core + 280 Distractors) ---")
    payload = CORE_DOCS + generate_distractors(280)
    base_url = endpoint.rsplit("/", 1)[0]
    # search_api.IngestRequest expects {"docs": [...]}, not a bare list.
    resp = requests.post(f"{base_url}/ingest", json={"docs": payload})
    resp.raise_for_status()
    print(f"Successfully ingested {resp.json()['ingested']} documents.")

    modes = [
        ("Exact Scan (Ground Truth)", True, 40),
        ("HNSW ANN (ef=40)", False, 40),
        ("HNSW ANN (ef=100)", False, 100)
    ]

    for mode_name, exact_scan, ef_search in modes:
        print(f"\n--- RUNNING EVALUATION: {mode_name} ---")
        recalls = []
        mrrs = []
        latencies = []

        for item in EVAL_QUERIES:
            body = {
                "query": item["query"],
                "top_k": 5,
                "ef_search": ef_search,
                "exact_scan": exact_scan
            }
            res = requests.post(endpoint, json=body)
            res.raise_for_status()
            data = res.json()
            
            latencies.append(data["latency_ms"])
            hits = data["results"]
            retrieved_ids = [h["doc_id"] for h in hits]
            target = item["target_id"]

            # Compute Recall@5
            recall = 1.0 if target in retrieved_ids else 0.0
            recalls.append(recall)

            # Compute MRR
            mrr = 0.0
            if target in retrieved_ids:
                rank = retrieved_ids.index(target) + 1
                mrr = 1.0 / rank
            mrrs.append(mrr)

        mean_recall = sum(recalls) / len(recalls)
        mean_mrr = sum(mrrs) / len(mrrs)
        mean_latency = sum(latencies) / len(latencies)

        print(f"  Mean Recall@5 : {mean_recall:.3f}")
        print(f"  Mean MRR      : {mean_mrr:.3f}")
        print(f"  Avg Latency   : {mean_latency:.3f} ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--endpoint", default="http://localhost:8000/search", help="FastAPI search endpoint URL")
    args = parser.parse_args()
    run_evaluation(args.endpoint)