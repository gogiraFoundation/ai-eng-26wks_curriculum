For Day 46 (Thu 10 Dec): Query rewriting and Bedrock Knowledge Bases, you are comparing your self-hosted retrieval pipeline against Amazon Bedrock Knowledge Bases (KB)—while also looking at how query rewriting (multi-query / HyDE / query decomposition) improves retrieval on underspecified or conversational prompts.
Here is a practical breakdown of the concepts, the Python retriever hook for eval/retrieval_eval.py, the exact AWS cost breakdown to watch (and tear down!), and a ready-to-fill README.md template.

1. Core concepts for Day 46

• Query Rewriting (Pre-retrieval):
	• What it is: Using a fast, cheap LLM (e.g., Nova Lite, Claude Haiku, or local qwen2.5:7b) to transform a messy user query before it hits the vector/lexical index.
	• Common patterns:
		1. Contextualization: Resolving pronouns in multi-turn chat ("How much does it cost?" → "How much does Amazon S3 Vectors storage cost?").
		2. Query Expansion / Multi-Query: Generating 2–3 paraphrases and fusing their results with RRF so synonym mismatches disappear.
		3. HyDE (Hypothetical Document Embeddings): Asking the LLM to write a fake, ideal 2-sentence answer first, then embedding that answer instead of the raw question so query and document embeddings sit in the same stylistic space.
• Amazon Bedrock Knowledge Bases (Managed RAG Retrieval):
	• Instead of managing pgvector, chunking scripts, embedding workers, and bm25s yourself, Bedrock KB connects directly to an S3 bucket, chunks & embeds documents automatically, stores them in a vector backend (OpenSearch Serverless, Aurora PostgreSQL, S3 Vectors, or Pinecone), and exposes a single bedrock-agent-runtime Retrieve API (which supports built-in hybrid search and query reformulation out of the box).

2. Cost note for your Day 46 deliverable (Watch the vector store!)

The biggest gotcha in Bedrock Knowledge Bases is not Bedrock itself—it is the backing vector database if you choose the default OpenSearch Serverless (AOSS):
Setting up a Bedrock Knowledge Base involves costs across API calls, embedding ingestion, and your chosen vector database. While the Retrieve API ($1.00 per 1,000 calls) and Titan Text Embeddings V2 ingestion are inexpensive (under $0.05 combined for small evaluation sets), the backing vector store can accrue significant charges if left active. OpenSearch Serverless requires a 2 OCU minimum (roughly $0.48/hr or $350/month), making prompt teardown essential, whereas Amazon S3 Vectors offers a much cheaper alternative at pennies total.

3. Wiring Bedrock KB into eval/retrieval_eval.py

To integrate Amazon Bedrock Knowledge Bases into your evaluation pipeline, you can hook the bedrock-agent-runtime client directly into eval/retrieval_eval.py to retrieve top results and map the returned S3 locations or metadata identifiers back to your local document schema.

4. Ready-to-fill README.md template for Day 46

A structured markdown template is provided to document your Day 46 lab results, compare metrics (Recall@5, Recall@10, MRR, nDCG@10, and latency) against previous dense and hybrid baselines, and track your resource teardown status.
Would you like me to:
• Write a small one-shot script (eval/seed_bedrock_kb.py) that uploads the 300 docs to S3, triggers KB ingestion, waits for sync completion, and runs the eval
• Add a query-rewriting wrapper (rewrite_query) using Bedrock Nova Lite / Claude Haiku (or local Ollama) to compare rewritten vs. raw queries