Today is Day 51 (Tuesday 15 Dec): no-answer and refusal behaviour, about 75 minutes.

1. 20 min reading the RAG pitfalls section of [Applied LLMs](https://applied-llms.org/).
2. 40 min adding an abstain path. The system should say it can't answer when the top retrieval score falls below a threshold, or when the model says it's unsure.
3. 15 min writing 10 test questions your docs can't answer. Pick ones close to your topics, such as a Traq lot that doesn't exist or a later-year ISO 50001 clause, so the retriever still returns something.

**Task:** measure the abstain rate on the unanswerable questions and the false-abstain rate on your 104 answerable queries. Your version-conflict docs are a good place to watch for false abstains.

**Check yourself:** in your domain, is a false abstain more costly than a hallucination?