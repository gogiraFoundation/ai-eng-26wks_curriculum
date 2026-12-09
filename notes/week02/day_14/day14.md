# Day 14 lab log: ship + review + exam hour

**Topic:** Clean code, GitHub Actions pytest, Skill Builder (prompt foundations), exam-map skills  
**Deliverable:** Green CI badge; tag `extract-v0.1`  
**Theory:** [day14_notes.md](./day14_notes.md)  
**Free resources:** [Foundations of Prompt Engineering](https://skillbuilder.aws/learn/VF6H4SZ1BU/foundations-of-prompt-engineering); MLA-C02 outline  
**Depends on:** Day 13 fixtures + pytest green locally

## Task status

- [ ] `requirements-dev.txt` pinned for CI — file exists but is no longer pinned: commit `fb9cd76` replaced it with an unpinned list that dropped `pytest`, `PyYAML` and `pytest-httpx`. `pytest` and `pytest-asyncio` re-added 7 Dec 2026 (uncommitted).
- [x] `.github/workflows/pytest.yml` runs `PYTHONPATH=src pytest tests/week02/` — workflow runs `pytest tests/week02/` with `PYTHONPATH=src`
- [ ] CI green + README badge — badge is in the README; CI failed on 6 Dec 2026 after `fb9cd76` removed `pytest`. Re-check once the requirements fix is pushed.
- [x] Tag `extract-v0.1` pushed
- [ ] Skill Builder: Foundations of Prompt Engineering (first half)
- [x] exam-map: 2.2.8 and 3.3.9 with Week 2 evidence — see `notes/exams/exam-map.md`

## Results

| Check | Outcome |
|---|---|
| Local pytest | `tests/week02/` 18 passed in the repo `.venv` (7 Dec 2026) |
| GitHub Actions | failed on 6 Dec 2026 (`pytest` missing from `requirements-dev.txt`); not re-run since |
| Tag | `extract-v0.1` |