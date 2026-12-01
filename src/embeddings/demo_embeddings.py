from embeddings import Embeddings

emb = Embeddings("Qwen/Qwen3-Embedding-0.6B")

query = "Which planet is known as the Red Planet?"
documents = [
    "Jupiter is the largest planet in our solar system.",
    "Mars gets its reddish color from iron minerals in its soil.",
    "Photosynthesis lets plants turn sunlight into energy.",
]

for text, score in emb.search_documents(query, documents, k=3):
    print(f"{score:.4f}: {text}")