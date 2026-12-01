Day 29 **what embeddings are and how similarity works**.

1. **30 minutes:** Read Jay Alammar's [The Illustrated Word2vec](https://jalammar.github.io/illustrated-wxord2vec/).
2. **25 minutes:** Follow the [Sentence Transformers quickstart](https://sbert.net/docs/quickstart.html). Embed 20 sentences and compute a cosine similarity matrix. A small model such as `all-MiniLM-L6-v2` is enough on your Mac.
3. **20 minutes:** Write a short note on when to use cosine similarity, dot product, or L2 distance, and what changes when the vectors are normalised (scaled so each one has length 1).

**Deliverable:** notebook `05-embeddings.ipynb` that embeds a small corpus, then for 5 queries shows the nearest neighbours by cosine similarity.

**Check yourself:** Why does normalising vectors make cosine equal to dot product?