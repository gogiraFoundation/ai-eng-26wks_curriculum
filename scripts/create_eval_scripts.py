# The Python code you want to write into the new file, stored as a multi-line string
script_content = '''from src.embeddings import Embeddings
import numpy as np

# 1. Initialize your custom Embeddings class
emb_obj = Embeddings("all-MiniLM-L6-v2")

# 2. Sample corpus and queries
corpus = [
    "Vector databases store high-dimensional embeddings for fast similarity search.",
    "Cosine similarity measures the angle between two normalized vectors.",
    "Chunking splits long documents into smaller segments before embedding.",
    "Asymmetric search matches short user queries against longer document passages."
]

queries = [
    "How do I measure distance between vectors?",
    "Splitting large files for RAG pipelines"
]

# 3. Embed documents and queries
corpus_embeddings = emb_obj.embed_documents(corpus)
query_embeddings = emb_obj.embed(queries)

# 4. Compute similarity and find top matches
scores = query_embeddings @ corpus_embeddings.T

for i, q in enumerate(queries):
    top_idx = np.argmax(scores[i])
    print(f"Query: '{q}'")
    print(f"  Best Match: '{corpus[top_idx]}' (Score: {scores[i][top_idx]:.3f})\\n")
'''

# Programmatically write this content into a new file
with open("run_evaluation.py", "w", encoding="utf-8") as f:
    f.write(script_content)

print("Successfully generated run_evaluation.py!")