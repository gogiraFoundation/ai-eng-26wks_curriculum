from embeddings import Embeddings
import numpy as np
import pandas as pd

pd.set_option("display.precision", 2)

emb = Embeddings("all-MiniLM-L6-v2")

categories = {
    "Planets": ["Mars is red.", "Jupiter is huge.", "Venus is toxic.", "Saturn has rings.", "Earth orbits Sun."],
    "Cooking": ["Boil pasta.", "Add salt to soup.", "Simmer sauce.", "Chop onions.", "Preheat oven."],
    "Code":    ["Functions return.", "Lists are mutable.", "Compile code.", "Variables store.", "Recursion loops."],
    "Weather": ["Heavy rain.", "Sunny skies.", "Storm approaching.", "Cold jacket.", "High humidity."],
}

# Flatten and track indices
sentences, labels, ranges = [], [], {}
for cat, s_list in categories.items():
    ranges[cat] = (len(sentences), len(sentences) + len(s_list))
    sentences.extend(s_list)
    labels.extend([f"[{cat[0]}] {s}" for s in s_list])

# Embed & compute cosine similarity matrix
vecs = emb.embed(sentences)
sim = vecs @ vecs.T
df = pd.DataFrame(sim, index=labels, columns=labels)

print(df.iloc[:5, :5], "\n")

print("--- Intra-Group Cohesion ---")
for cat, (start, end) in ranges.items():
    sub = sim[start:end, start:end]
    score = sub[~np.eye(end - start, dtype=bool)].mean()
    print(f"{cat}: {score:.3f}")