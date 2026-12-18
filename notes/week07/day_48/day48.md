                                                                               |
| 48  | Sat 12 Dec | Build day: retriever comparison             | reports/retriever-comparison.md with the table and a chosen default.                      |
                                                   |


Today is Day 48 (Saturday 12 Dec), a build day on comparing retrievers, with about 3 hours planned:

1. 40 min giving all the retrievers one shared interface.
2. 60 min running the full grid of 2 chunking strategies against 5 retrievers.
3. 40 min digging into 10 of the failures.
4. 40 min writing it up.

**Task:** write `reports/retriever-comparison.md`, with the comparison table and the retriever you choose as your default.

**Check yourself:** which single change gave the biggest improvement?

**Resources:** the [DataTalksClub LLM Zoomcamp](https://github.com/DataTalksClub/llm-zoomcamp) and the paper [Lost in the Middle](https://arxiv.org/abs/2307.03172).

Thursday's work gives you a head start. Your expanded set of 123 core docs and 104 queries is uncommitted on your Mac, and so is `eval/category_breakdown.py`. That script already scores BM25, embedding search and the two combined by query category, which covers most of the grid. Its category table also points to good failures to analyse: old and new versions of the same document, and exact IDs, where embedding search does badly. If you built the Bedrock Knowledge Base on Thursday, add it as a fifth column using `eval/export_core_docs.py --map-results`.