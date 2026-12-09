# RepoPilot

An agentic AI pipeline that reviews pull requests. It reads the PR diff, asks Claude for a structured review, and posts it as a single advisory comment. Runs as a GitHub Actions check.

**Status:** early build. Phases 0-1 (setup and a single-reviewer vertical slice) are done: the Action has reviewed a real PR and updated its comment on re-push. There are no eval results yet, so review quality is unmeasured. See [IMPLEMENTATION.md](IMPLEMENTATION.md) for the phase plan.

## What works today

- GitHub Action on PR `opened`, `synchronize` and `reopened`. A new push cancels the stale run.
- Fetches the PR metadata and diff through the GitHub API (PR code is never checked out or executed).
- Diff-size guard: oversized diffs are truncated on a line boundary, with a notice in the comment.
- One Claude call using structured outputs, so the review is schema-validated (`file`, `line`, `severity`, `category`, `message`).
- Posts one summary comment and updates it in place on re-push, so it never duplicates.
- LangGraph workflow (`prepare -> review`), ready to fan out in later phases.
- Eval harness (`make eval`): 8 labeled starter cases, an offline replay runner and a scorer for precision, recall, comments per PR, cost and latency. No baseline has been run yet.
- Offline unit tests (the LLM is faked) and ruff lint, both passing.

## Not built yet

| Planned | Phase |
| --- | --- |
| Context node, read-only repo tools, inline comments on diff lines | 2 |
| Lint and test results as context | 2 |
| Larger eval set (starter set of 8 exists; the plan calls for 20-30) and a measured baseline | 3 |
| Parallel security and quality agents, aggregator, verifier, confidence score | 4 |
| Webhook service, ARQ queue, durable graph state | 5 |
| Memory (pgvector, feedback loop) and RAG over repo docs and guidelines | 6 |
| Human in the loop | 7 |

## Run it

Add an `ANTHROPIC_API_KEY` secret (RepoPilot currently supports Claude only) in the repo settings and open a PR from a branch in the same repo (fork PRs are skipped because they get no secrets). The workflow installs RepoPilot from a commit pinned in `REPOPILOT_REF` in `.github/workflows/repopilot.yml`; bump it to roll out new code.

Locally:

```
make setup
cp .env.example .env        # fill in the keys
REPOPILOT_PR=<n> .venv/bin/python -m repopilot
make test lint
```

## Docs

| File | What it holds |
| --- | --- |
| [docs/learning/](docs/learning/01-how-repopilot-works.md) | Beginner guides: how RepoPilot works, and what evals are |
| [IMPLEMENTATION.md](IMPLEMENTATION.md) | Phased build plan with a "done when" check per phase |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Code guide: how a review flows through the current code |
| [plan.md](plan.md) | Original vision notes |
| [REVIEW.md](REVIEW.md) | Design review of the vision, with the reasoning behind the changes |

## Why this project

It targets the EY GDS AI Automation Engineer role (req 1735916): agent frameworks, RAG, evaluation, and AI inside CI/CD.

## Rule for the resume

The resume lists this project as in development. Update the wording only after the matching phase's "done when" check in IMPLEMENTATION.md is met. Never claim a number (precision, recall, latency) that the eval results do not show.
