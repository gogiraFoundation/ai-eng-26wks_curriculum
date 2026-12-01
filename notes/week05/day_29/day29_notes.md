```markdown
# Day 29 log notes

**Topic:** what embeddings are and how similarity works

Embeddings are lists of numbers (vectors) that represent the meaning of data such as words, images, or audio as coordinates in a high-dimensional space. By turning meaning into geometry, AI systems can measure how similar two items are by how close their coordinates sit.

Embeddings and similarity act as a translator that lets AI grasp context and relationships.

## What are embeddings?

Think of an embedding as a GPS coordinate for meaning.

Imagine a giant map of every concept. Instead of organising things alphabetically, an AI organises them by what they mean and how they are used.

- In the "food" neighbourhood, apple, banana, and orange sit next to each other.
- In the "tech" neighbourhood, laptop, keyboard, and mouse sit close together.
- A word like Apple (the company) might sit somewhere in between, bridging the gap based on context.

Instead of two map coordinates (latitude and longitude), an AI creates a list of hundreds or thousands of numbers (a vector) for every piece of data. Each number represents a hidden feature or trait, such as whether the item is alive, edible, emotional, or technical.

## What is similarity?

Once everything is placed on this "meaning map," similarity is measuring the distance between two points.

If two items have similar lists of numbers, they sit close together and have high similarity. If their numbers differ a lot, they sit far apart.

| Comparison | Map distance | Similarity score | Why |
| --- | --- | --- | --- |
| "Puppy" vs "Dog" | Very close | High | Almost the same meaning and context |
| "I love coding" vs "Programming is fun" | Very close | High | Shared meaning even with zero overlapping words |
| "Puppy" vs "Toaster" | Very far | Low | Unrelated meanings and contexts |

Note: AI engineers often use cosine similarity, which checks whether two points point in the same direction rather than only measuring the straight-line distance between them.

## Why this matters in everyday life

Because embeddings focus on meaning rather than exact keyword matching, they power many tools you use every day:

- **Smarter search:** If you search a help centre for "how to get my money back," embeddings help the system find the "Refund Policy" even when none of the words match.
- **Recommendations:** When you finish a film on Netflix or a song on Spotify, the app looks at its embedding and recommends titles sitting next to it on the map.
- **AI chatbots:** When you ask a question about a large document, the system turns your question into an embedding and retrieves the paragraphs with the highest similarity scores.

## How AI learns embeddings

AI learns embeddings through a large "fill-in-the-blank" guessing game. It adjusts the numbers each time it is wrong until similar concepts end up with matching coordinates.

Nobody manually types the numbers for every word or picture. The model figures them out by reading huge amounts of text, looking at millions of images, and spotting patterns.

### Step 1: Random guesses

At the start of training, the model knows nothing. It assigns a random list of numbers to every word. At this stage, dog, toaster, and democracy are scattered randomly across the map.

### Step 2: The guessing game

To organise the map, the model plays a prediction game on real data from the internet, books, and articles.

- In text: it hides a word, for example "The cute little ____ barked at the mailman."
- In images: it asks whether two photos show the same type of object.

It uses its current (mostly random) numbers to guess. Early on, it might guess something absurd like "toaster."

### Step 3: Nudging the numbers

Every wrong guess is corrected by an algorithm. The model slightly tweaks the numbers for the words involved:

- It pushes dog and puppy closer to words like barked, cute, and mailman.
- It pushes toaster far away from those words.

### Step 4: Repeat billions of times

The model repeats this guessing and nudging process billions of times.

Over time, words that appear in similar contexts get similar nudges. Because dog and puppy both show up next to bark, leash, vet, and bone, their vectors become almost identical.

By the end of training, the model has built an organised map of meaning without anyone explaining what a "dog" is.

## Why embeddings pick up human bias

Embeddings pick up human biases because models learn from patterns in human-created data. They treat social stereotypes and historical inequalities as statistical facts.

An AI has no concept of right, wrong, or real-world fairness. It maps words by how often they appear together.

### How bias enters the meaning map

- **Historical patterns:** Older books and the internet contain frequent stereotypes. If "doctor" appears next to "he" far more often than "she," the model places doctor closer to man than woman.
- **No moral filter:** In the fill-in-the-blank game, the only goal is accurate prediction. The model does not know that linking certain names, genders, or backgrounds to jobs or traits is unfair; it only sees a pattern and nudges numbers to match it.
- **Unequal representation:** If some groups appear less often, or mostly in negative stories, the map ends up skewed with fewer positive associations for those concepts.

### Real-world examples of embedding bias

| Biased association | Why it happens on the map | Real-world impact |
| --- | --- | --- |
| Professions and gender | "Nurse" sits closer to "woman"; "engineer" sits closer to "man" | Resume-screening tools may rank male applicants higher for tech jobs |
| Names and sentiment | Names from some backgrounds sit closer to negative words because of biased news coverage | Credit or tenant screening systems may unfairly flag applications |
| Languages and dialects | Standard English sits closer to "professional" than regional dialects or slang | Customer-service bots or grading tools may misunderstand or penalise non-standard phrasing |

### How engineers try to fix it

- **Data balancing:** Add more diverse examples so the model sees more equal associations (for example pairing "she" and "doctor" more often).
- **Math adjustments:** Identify the direction of bias on the map (such as the line between "man" and "woman") and shift neutral words like "doctor" toward the middle.

## Why does normalising vectors make cosine equal to the dot product?

Normalising vectors forces their lengths to equal 1, which cancels the denominator in the cosine similarity formula and leaves only the dot product.

Think of a vector as an arrow from the centre of the meaning map to a word. That arrow has two traits: direction (meaning) and length (magnitude).

### What the formulas look like

Cosine similarity measures the angle between two arrows \(A\) and \(B\):

\[
\text{Cosine similarity} = \frac{A \cdot B}{\|A\| \times \|B\|}
\]

- \(A \cdot B\) (dot product): multiplies matching coordinates and adds them up. It depends on both angle and length.
- \(\|A\|\) and \(\|B\|\) (lengths): measure how long each arrow is. Dividing by them removes length so you only compare direction.

### What normalisation does

Normalising a vector shrinks or stretches the arrow while keeping the same direction until its length equals 1 (a unit vector).

Once both arrows are normalised:

- \(\|A\| = 1\)
- \(\|B\| = 1\)

Plug those lengths back in:

\[
\text{Cosine similarity} = \frac{A \cdot B}{1 \times 1} = A \cdot B
\]

Dividing by 1 changes nothing, so cosine similarity and the dot product become the same number.

### Why engineers use this trick

- **Faster maths:** Computing lengths needs squares and square roots, which is slow when searching millions of embeddings.
- **Pre-computed speed:** Normalise embeddings once before storing them. At query time, only the faster dot product is needed.

## When to use cosine, dot product, or L2

Choose cosine similarity when only direction (meaning) matters, dot product when magnitude (popularity or strength) also matters, and L2 distance when exact spatial closeness matters. After normalisation, all three produce the same rankings.

| Metric | What it measures | Best used when... | Example use case |
| --- | --- | --- | --- |
| Cosine similarity | Angle between vectors (ignores length) | Text lengths vary, or only semantic meaning matters | Comparing a 5-word query to a 500-word article |
| Dot product | Angle and length | Length carries a useful signal such as popularity, confidence, or frequency | Recommending products where popular items have longer vectors |
| L2 distance (Euclidean) | Straight-line distance between tips | The model was trained with L2 loss, or exact spatial clustering matters | Facial recognition embeddings or clustering fixed-size points |

### 1. Cosine similarity (direction)

- Measures the cosine of the angle between two arrows. Score ranges from \(-1\) (opposites) to \(1\) (same direction); \(0\) means unrelated.
- Useful for text: a long document often has a longer vector than a short sentence. Cosine ignores that length difference so a short query can still match a long relevant document.
- Caveat: it treats a weak generic signal the same as a strong confident one if they point the same way.

### 2. Dot product / inner product (direction + length)

- Multiplies matching numbers and adds them up. Larger means more similar; there is no fixed range.
- Useful when length carries meaning, for example boosting popular films or frequent buyers in recommendations.
- Caveat: if length is accidental noise (such as document length), long vectors unfairly dominate results.

### 3. L2 / Euclidean distance (spatial closeness)

- Measures ruler distance between two points. \(0\) means identical; larger means farther apart.
- Useful when models (especially in vision, such as face verification) are trained to push different items apart and pull matches together in space.
- Caveat: in high dimensions (for example 1,536-d embeddings), two arrows in the same direction can still have a large L2 distance if one is much longer.

## What changes when vectors are normalised?

Normalising scales every vector so its length equals 1. All points then sit on the surface of a unit hypersphere.

Once every vector has length 1:

1. **Cosine equals dot product**

\[
\text{Cosine} = \frac{A \cdot B}{1 \times 1} = A \cdot B
\]

2. **L2 becomes tied to cosine / dot product**

\[
\text{L2 distance}^{2} = 2 - 2(A \cdot B)
\]

- Identical (\(A \cdot B = 1\)): L2 = \(0\)
- Unrelated (\(A \cdot B = 0\)): L2 = \(\sqrt{2} \approx 1.41\)
- Exact opposites (\(A \cdot B = -1\)): L2 = \(2\)

3. **All three metrics give the same rankings**

Because L2 shrinks as the dot product grows, sorting by highest cosine, highest dot product, or lowest L2 returns the same top matches in the same order.

## Rule of thumb

- **Match the training metric:** Check the model docs (OpenAI, Cohere, Hugging Face, and so on) and use the metric it was trained with.
- **Normalise for speed:** If the model expects cosine similarity, normalise vectors ahead of time and configure the vector database for dot product. Same results, faster maths.
```

### Task
A notebook, `05-embeddings.ipynb`, that shows the nearest neighbours for 5 queries.

### Observation

