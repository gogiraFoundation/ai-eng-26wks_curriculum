Week 6 · Ingestion and chunking pipeline



Status: This week.
Day 38 · Wed 2 Dec · PII detection and redaction
Task: Test that asserts fake PII is masked before embedding.
Amazon Comprehend: PII detection - The managed option - detect and redact PII entities, useful for the ADR-style comparison.
Microsoft Presidio (GitHub) - The open-source redaction toolkit - the local path for masking before embedding.
Status: This week.
Day 39 · Thu 3 Dec · Event-driven ingestion on AWS
Task: Upload a file to S3 and see chunks appear in your store; re-upload does not duplicate.
AWS Lambda with Amazon S3 - The tutorial for the exact trigger your pipeline uses: S3 upload fires a Lambda.
Amazon S3 event notifications - The reference for event types and filters, including how to avoid duplicate processing.