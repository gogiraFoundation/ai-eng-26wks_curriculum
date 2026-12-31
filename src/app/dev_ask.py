from fastapi import FastAPI

from src.app.ask import router, get_retriever, get_llm_client


class FakeRetriever:
    async def retrieve(self, query, *, top_k):
        return [
            {
                "text": "RAG combines a parametric generator with a "
                        "non-parametric dense passage index.",
                "source_url": "https://arxiv.org/abs/2005.11401",
            },
            {
                "text": "The non-parametric memory can be replaced to "
                        "update the model's knowledge.",
                "source_url": "https://arxiv.org/abs/2005.11401",
            },
        ]


class FakeLLM:
    async def generate(self, *, system_prompt, user_prompt):
        return (
            "RAG combines a parametric generator with a non-parametric "
            "dense passage index [1]. The index can be replaced to "
            "update knowledge [2]."
        )


app = FastAPI(title="ask-dev")
app.include_router(router)
app.dependency_overrides[get_retriever] = lambda: FakeRetriever()
app.dependency_overrides[get_llm_client] = lambda: FakeLLM()