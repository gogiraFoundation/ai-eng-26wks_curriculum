import json

# Define notebook structure (Cells)
notebook = {
    "cells": [
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": [
                "# Nearest Neighbor Search with Embeddings\n",
                "\n",
                "This notebook demonstrates how to use our custom `Embeddings` class to encode a corpus of sentences and perform top-k semantic search for custom queries."
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "from embeddings import Embeddings\n",
                "import pandas as pd\n",
                "\n",
                "pd.set_option(\"display.precision\", 3)\n",
                "\n",
                "# Initialize the embeddings wrapper\n",
                "emb_obj = Embeddings(\"all-MiniLM-L6-v2\")\n",
                "\n",
                "# Our test corpus across 4 domains\n",
                "sentences = [\n",
                "    # Planets\n",
                "    \"Mars is called the Red Planet.\",\n",
                "    \"Jupiter is the largest planet in the solar system.\",\n",
                "    \"Venus has a thick, toxic atmosphere.\",\n",
                "    \"Saturn is famous for its rings.\",\n",
                "    \"The Earth orbits the Sun once a year.\",\n",
                "    # Cooking\n",
                "    \"Boil the pasta in salted water.\",\n",
                "    \"Add a pinch of salt to the soup.\",\n",
                "    \"Simmer the sauce for ten minutes.\",\n",
                "    \"Chop the onions finely before frying.\",\n",
                "    \"Preheat the oven to 180 degrees.\",\n",
                "    # Programming\n",
                "    \"A function returns a value.\",\n",
                "    \"Python lists are mutable sequences.\",\n",
                "    \"Compile the program before running it.\",\n",
                "    \"A variable stores a value in memory.\",\n",
                "    \"Recursion is when a function calls itself.\",\n",
                "    # Weather\n",
                "    \"It is raining heavily outside.\",\n",
                "    \"The forecast calls for sunny skies.\",\n",
                "    \"A storm is approaching the coast.\",\n",
                "    \"Wear a jacket; it's cold today.\",\n",
                "    \"Humidity makes the heat feel worse.\",\n",
                "]"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# Precompute normalized corpus embeddings once\n",
                "corpus_embeddings = emb_obj.embed_documents(sentences)\n",
                "print(f\"Corpus embedding shape: {corpus_embeddings.shape}\")"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                "# 5 diverse queries targeting different categories\n",
                "queries = [\n",
                "    \"Which planet is the biggest?\",\n",
                "    \"How do I cook pasta?\",\n",
                "    \"Explain mutable sequences in Python.\",\n",
                "    \"Is it going to rain or storm outside?\",\n",
                "    \"Tell me about Mars.\",\n",
                "]\n",
                "\n",
                "# Run top-3 search for each query\n",
                "results = []\n",
                "for q in queries:\n",
                "    hits = emb_obj.search_documents(q, sentences, k=3)\n",
                "    top_match, top_score = hits[0]\n",
                "    results.append({\n",
                "        \"Query\": q,\n",
                "        \"Top Match\": top_match,\n",
                "        \"Score\": top_score\n",
                "    })\n",
                "\n",
                "# Display results in a clean DataFrame\n",
                "df_results = pd.DataFrame(results)\n",
                "display(df_results)"
            ]
        }
    ],
    "metadata": {
        "language_info": {
            "name": "python"
        }
    },
    "nbformat": 4,
    "nbformat_minor": 2
}

# Write out to 05-embeddings.ipynb
with open("05-embeddings.ipynb", "w", encoding="utf-8") as f:
    json.dump(notebook, f, indent=2)

print("Successfully generated 05-embeddings.ipynb!")