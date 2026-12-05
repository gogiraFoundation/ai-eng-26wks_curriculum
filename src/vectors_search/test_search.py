# src/vectors_search/test_search.py
"""Test script to query the FastAPI search endpoint and inspect retrieved chunks."""

import requests

def test_search(query: str, endpoint: str = "http://localhost:8000/search", top_k: int = 3):
    payload = {
        "query": query,
        "top_k": top_k,
        "ef_search": 40,
        "exact_scan": False
    }

    print(f"\nQuery: '{query}'")
    print("-" * 60)

    response = requests.post(endpoint, json=payload)
    if response.status_code != 200:
        print(f"Error {response.status_code}: {response.text}")
        return

    data = response.json()
    print(f"Latency: {data['latency_ms']} ms | Results found: {len(data['results'])}\n")

    for idx, hit in enumerate(data["results"], 1):
        print(f"[{idx}] Doc ID: {hit['doc_id']} (Score: {hit['cosine_sim']:.4f})")
        print(f"    Section: {hit['metadata'].get('section', 'N/A')}")
        print(f"    Content: {hit['content'][:120]}...\n")


if __name__ == "__main__":
    # Test query targeting your ingested documentation
    test_search("How do I split long documents into smaller passages?")