Day 39 · Thu 3 Dec · Event-driven ingestion on AWS

**Task:** Upload a file to S3 and see chunks appear in your store; re-upload does not duplicate.

- **AWS Lambda with Amazon S3:** the tutorial for the exact trigger your pipeline uses (S3 upload fires a Lambda).
- **Amazon S3 event notifications:** the reference for event types and filters, including how to avoid duplicate processing.

**Status (7 Dec 2026):** the lines above are the syllabus excerpt, not notes. The work for this day is in `notes/week06/day_39/day39.md` (design and review findings) and `src/pipeline/lambda_handler.py`. No live S3 run is recorded; see the Status / Correction section in `day39.md`.
