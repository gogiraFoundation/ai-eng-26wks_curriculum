Today is Day 52 (Wednesday 16 Dec): Bedrock Guardrails, about 75 minutes.

1. 25 min reading the [Bedrock Guardrails docs](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails.html) on content filters, denied topics, PII and word filters.
2. 35 min creating a guardrail and applying it through the Converse API's `guardrailConfig`.
3. 15 min testing it with 10 adversarial inputs. Include a few prompt-injection attempts, a request for PII, and one of yesterday's unanswerable questions, so you can see where guardrails stop and your abstain path takes over.

**Task:** save the guardrail ARN in your config, and make a table showing which inputs were blocked or masked.

**Check yourself:** which Guardrails policies apply to the input, which to the output, and which to both?

Guardrails charge per policy and per unit of text, so delete the guardrail if you won't keep using it.
