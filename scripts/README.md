# Lab runners (weeks 2–6)

Thin shell wrappers around existing Python entrypoints and [`infra/iam-setup/scripts/auth.sh`](../infra/iam-setup/scripts/auth.sh). They do not replace `infra/run-setup.sh` (IAM apply).

**Region:** `eu-north-1` · **Profile:** `agent-toolkit` (from `.env`)

## Session

```bash
bash scripts/session-start.sh    # aws login + Bedrock check (IAM user, not root)
bash scripts/session-end.sh      # list hourly resources; teardown hints
```

Daily runners refuse account root unless `ALLOW_ROOT=1` (deploy helpers set this).

| Helper | Role |
|--------|------|
| `lib/env.sh` | Parse `.env` without sourcing |
| `lib/common.sh` | `REPO_ROOT`, `PYTHON`, `AWS_PROFILE` / `AWS_REGION` |
| `lib/require-aws.sh` | Identity check; optional `--bedrock` |

## Ports

| Service | Port |
|---------|------|
| Week 2 extract / week 4 gateway | `8000` |
| Week 5 search API | `8001` |
| Redis | `6379` |
| pgvector | `5433` |

## Per week

| Week | Primary commands |
|------|------------------|
| 2 | `bash scripts/week02/run-tools-loop.sh` · `run-extract-api.sh` · `smoke-extract.sh` |
| 3 | `bash scripts/week03/run-harness.sh` · `run-benchmarks.sh` · `sync-prompt-management.sh` |
| 4 | `bash scripts/week04/run-local.sh` · `smoke-bedrock-sse.sh` · `run-docker.sh` · `deploy.sh` (root) · `scale-to-zero.sh` |
| 5 | `bash scripts/week05/up-pgvector.sh` · `run-search-api.sh` · `smoke-search.sh` · `run-eval-recall.sh` · `s3-vectors-trial.sh` / `teardown-s3-vectors.sh` |
| 6 | `bash scripts/week06/run-local-pipeline.sh` (needs search API on 8001) |

## Deferred (week 6 AWS ingest)

Lambda package / S3 provision / live S3 smoke are **not** in this tree. Lambda cannot reach a Mac-local search API. Add those runners after the search API has a public or VPC URL (for example week 4 ECS).

## Teardown

```bash
bash scripts/session-end.sh
bash infra/session-resources.sh teardown   # root
bash scripts/week05/teardown-s3-vectors.sh
```
