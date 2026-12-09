# RepoPilot

An agentic AI pipeline that reviews pull requests. It reads the diff, runs lint and tests, retrieves the repo's own docs and coding guidelines (RAG), and posts a structured review with suggested tests and doc updates. Runs as a GitHub Actions check.

**Status:** planned. Build starts the week of 2 Nov 2026. See [PLAN.md](PLAN.md).

## Why this project

It targets the EY GDS AI Automation Engineer role (req 1735916): agent frameworks, RAG, evaluation, and AI inside CI/CD. Everything uses well-documented tools a developer can pick up in days. [JD-MAPPING.md](JD-MAPPING.md) maps each requirement to a feature.

## Docs

| File | What it holds |
| --- | --- |
| [PLAN.md](PLAN.md) | Day-by-day build plan for one week |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Agent graph, tech choices, repo layout |
| [EVALUATION.md](EVALUATION.md) | Dataset, metrics, how results are reported |
| [LEARNING.md](LEARNING.md) | What to learn each day, with links to search for |
| [CHECKLIST.md](CHECKLIST.md) | Progress tracker and definition of done |
| [JD-MAPPING.md](JD-MAPPING.md) | Job requirement to feature mapping |

## Rule for the resume

The resume lists this project as in development. Update the wording only after the matching checklist item is done. Never claim a number (precision, recall, latency) that the eval results do not show.
