
2. Structuring Your Overlap@5 Experiment

To complete your 35-minute practical comparison cleanly, use the exact same corpus and 5 queries from your 05-embeddings.ipynb notebook so you have an immediate baseline:
1. Baseline Run (all-MiniLM-L6-v2):
	• Encode your corpus and queries with normalize_embeddings=True.
	• Store the top-5 document indices for each query.
2. Comparison Run (nomic-embed-text-v1.5 or text-embedding-3-small):
	• Note if using Nomic: Remember to prepend "search_document: " to your corpus texts and "search_query: " to your 5 queries before encoding, otherwise retrieval quality drops significantly.
	• Store the top-5 document indices for each query.
3. Compute Overlap@5:
	• For each query, take the intersection of the two top-5 sets and divide by 5:
\(\text{Overlap@5}=\frac{|{}\text{Top5}_{\text{Model\ A}}\cap \text{Top5}_{\text{Model\ B}}|{}}{5}\)
	• What to look for: Where the two models disagree (e.g., an Overlap@5 of 0.40 or 0.60), inspect the specific documents they ranked differently. You will often see all-MiniLM-L6-v2 matching surface-level keywords while the larger model captures deeper semantic intent—or truncates less information if your documents exceed 256 tokens.