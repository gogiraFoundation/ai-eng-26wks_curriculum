# Day 43: Retrieval metrics (recall@k, MRR, nDCG)

**Date:** Mon 7 Dec 2026  
**Topic:** Retrieval metrics: recall@k, MRR and nDCG  
**Deliverable:** `eval/retrieval_eval.py` printing recall@5, recall@10 and MRR for the current dense retriever.

## Task

Write a small scorecard script, `eval/retrieval_eval.py`, that grades how well your retriever (the "robot") finds the relevant documents (the "toys") for a set of test questions.

## What the three grades mean

Picture a toy box (your document store) and a robot (your retriever). You ask for the 3 red cars (the relevant documents) and the robot returns a ranked list of guesses.

- **Recall@k: did you find them in time?**  
  You say: "Bring me your best 5 guesses" (k = 5). If 2 of your 3 red cars are in that pile, Recall@5 is 2/3 (67%). With 10 guesses (k = 10) and all 3 red cars in the pile, Recall@10 is 3/3 (100%). Order doesn't matter; only whether the right toys made it into the pile.

- **MRR (mean reciprocal rank): how fast did you find the very first one?**  
  Line up the guesses from 1st to 10th and look only at where the first red car appears.
  - 1st toy: 1 point (1/1).
  - 2nd toy: half a point (1/2).
  - 3rd toy: a third of a point (1/3).
  - No red car in the list: 0 points.

  MRR is the average of these points across all your test questions.

- **nDCG: did you put all the best toys near the front?**  
  You want all 3 red cars at the front of the line, not buried at the back. nDCG gives big gold stars for good toys at spots 1 and 2, and tiny stickers for good toys at spots 9 and 10. It then compares the robot's line to a perfect line and returns a score between 0 and 1 (0% to 100%).

## What today's task asks for

Write `eval/retrieval_eval.py` so that it:

1. Runs a set of test queries against the current dense retriever.
2. Checks the top 5 and top 10 results for each query against the known relevant documents.
3. Prints **recall@5**, **recall@10** and **MRR**.

nDCG is explained for understanding; the script only needs to print the first three.