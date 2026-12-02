import numpy as np
from sentence_transformers import SentenceTransformer

# 1. Define the 20-sentence corpus and 5 test queries
corpus = [
    "Vector databases store high-dimensional embeddings for fast similarity search.",
    "Cosine similarity measures the angle between two normalized vectors.",
    "L2 distance calculates the straight-line Euclidean distance between points.",
    "Chunking splits long documents into smaller segments before embedding.",
    "Amazon Titan Text Embeddings V2 supports up to 8,192 input tokens.",
    "Matryoshka representation learning allows truncating embedding dimensions.",
    "Apple Silicon Macs use unified memory to accelerate local PyTorch models.",
    "Quantization reduces model precision from float32 to int8 to save RAM.",
    "Asymmetric search matches short user queries against longer document passages.",
    "Tokenization breaks raw text into subword units before neural network processing.",
    "Retrieval-augmented generation combines vector search with a language model.",
    "Cross-encoders score query-document pairs jointly for higher reranking accuracy.",
    "Dense retrievers map text to low-dimensional continuous vector spaces.",
    "Sparse retrieval methods like BM25 rely on exact keyword frequency matching.",
    "Fine-tuning domain-specific embedding models improves retrieval relevance.",
    "Context windows define the maximum token limit a model can process at once.",
    "Hugging Face MTEB benchmarks embedding models across diverse evaluation tasks.",
    "Vector normalization scales vectors to unit length so dot product equals cosine.",
    "Batch processing speeds up embedding generation for large document collections.",
    "Semantic caching stores previous query results to minimize redundant computations."
]

queries = [
    "How do I measure distance between vectors?",
    "Running embedding models locally on a MacBook",
    "Splitting large files for RAG pipelines",
    "Reducing vector storage size without losing accuracy",
    "What is the maximum token limit for retrieval models?"
]

print(f"Loaded {len(corpus)} corpus documents and {len(queries)} queries.\n")

# 2. Load Models (Automatically leverages Apple Silicon 'mps' if available)
print("Loading models...")
minilm = SentenceTransformer("all-MiniLM-L6-v2")
nomic = SentenceTransformer("nomic-embed-text-v1.5", trust_remote_code=True)

# 3. Encode Corpus & Queries
print("Encoding with all-MiniLM-L6-v2...")
minilm_doc_emb = minilm.encode(corpus, normalize_embeddings=True)
minilm_query_emb = minilm.encode(queries, normalize_embeddings=True)

print("Encoding with nomic-embed-text-v1.5 (applying task prefixes)...")
# Nomic requires explicit task prefixes for optimal asymmetric retrieval performance
nomic_docs = [f"search_document: {doc}" for doc in corpus]
nomic_queries = [f"search_query: {q}" for q in queries]

nomic_doc_emb = nomic.encode(nomic_docs, normalize_embeddings=True)
nomic_query_emb = nomic.encode(nomic_queries, normalize_embeddings=True)

# 4. Compute Cosine Similarity (Dot product works directly because vectors are normalized)
minilm_scores = minilm_query_emb @ minilm_doc_emb.T
nomic_scores = nomic_query_emb @ nomic_doc_emb.T

# 5. Calculate Overlap@5 and Inspect Disagreements for each query
k = 5
overlaps = []

print("\n" + "="*50)
print(f"RESULTS: TOP-{k} OVERLAP & DISAGREEMENT ANALYSIS")
print("="*50 + "\n")

for i, query in enumerate(queries):
    # Extract top-k indices ranked by highest similarity score
    top_k_minilm = set(np.argsort(minilm_scores[i])[::-1][:k])
    top_k_nomic = set(np.argsort(nomic_scores[i])[::-1][:k])
    
    # Calculate intersection over k
    shared_docs = top_k_minilm.intersection(top_k_nomic)
    overlap_score = len(shared_docs) / k
    overlaps.append(overlap_score)
    
    print(f"Query {i+1}: '{query}'")
    print(f"  Overlap@{k}            : {overlap_score:.2f} ({len(shared_docs)}/{k} documents shared)")
    
    # Find indices where the models disagree (in one top-5 list, but not both)
    disagree_indices = top_k_minilm.symmetric_difference(top_k_nomic)
    
    if disagree_indices:
        print("  Disagreements (Ranked in top-5 by only one model):")
        for idx in sorted(disagree_indices):
            model_source = "MiniLM only" if idx in top_k_minilm else "Nomic only"
            print(f"    - [{model_source}] (Doc index {idx}): \"{corpus[idx]}\"")
    else:
        print("  Complete agreement across top-5 rankings!")
    print("-" * 50 + "\n")

avg_overlap = np.mean(overlaps)
print("=" * 50)
print(f"Average Overlap@{k} across all queries: {avg_overlap:.2f}")
print("=" * 50)


import matplotlib.pyplot as plt

# Set up the plot for the first query as an example
query_idx = 0
top_k = 5

minilm_top_scores = np.sort(minilm_scores[query_idx])[::-1][:top_k]
nomic_top_scores = np.sort(nomic_scores[query_idx])[::-1][:top_k]

x = np.arange(top_k)
width = 0.35

fig, ax = plt.subplots(figsize=(10, 5))
rects1 = ax.bar(x - width/2, minilm_top_scores, width, label='all-MiniLM-L6-v2', color='skyblue')
rects2 = ax.bar(x + width/2, nomic_top_scores, width, label='nomic-embed-text-v1.5', color='salmon')

ax.set_ylabel('Cosine Similarity Score')
ax.set_title(f'Top-{top_k} Similarity Scores for Query: "{queries[query_idx]}"')
ax.set_xticks(x)
ax.set_xticklabels([f'Rank {i+1}' for i in range(top_k)])
ax.legend()

plt.tight_layout()
plt.show()