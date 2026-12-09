# Implementation Plan: RepoPilot

Companion to `plan.md` (vision) and `REVIEW.md` (design review). This file is the build order, with a goal, tasks, and a "done when" check per phase.

## Strategy

The README promises a working GitHub Actions check in about a week. The full design (webhook, ARQ queue, Postgres memory, HITL) is larger. So:

- **Phases 1-4 (week 1):** run everything inside a GitHub Action. No server, no queue. This gives a demoable product and real eval numbers.
- **Phases 5-7 (after):** move to the production architecture (webhook + ARQ + durable state + memory + HITL), reusing the same graph.

*Why:* the review logic (graph, prompts, evals) is the same either way. Only the trigger and hosting change. Proving the logic first avoids building infrastructure around a reviewer that doesn't work yet.

## Tech stack

| Concern | Choice |
| --- | --- |
| Language | Python 3.12 |
| Orchestration | LangGraph |
| LLM | Claude via the Anthropic SDK (model id from config, not hard-coded) |
| GitHub | `PyGithub` or `httpx` + GitHub App / `GITHUB_TOKEN` |
| Retrieval | Postgres + pgvector (SQLite + FAISS acceptable for phases 1-4) |
| Code parsing | tree-sitter |
| Queue (phase 5) | ARQ + Redis |
| Tracing | Langfuse or LangSmith |
| Tests | pytest |

## Repo layout

```
repo-pilot-agent/
  src/repopilot/
    github/        # fetch diff, post review, signature check
    graph/         # state, nodes, graph wiring
    agents/        # security.py, quality.py (later docs.py, testing.py)
    context/       # diff parsing, retrieval, file tools
    aggregate/     # dedup, rank, verify, confidence
    memory/        # phase 6
    config.py
  evals/           # golden PRs, runner, metrics
  tests/
  .github/workflows/repopilot.yml
  pyproject.toml
```

## Phase 0: Setup (half a day)

- `pyproject.toml`, `uv` or `venv`, ruff, pytest, pre-commit.
- `config.py` with env-based settings (API keys, model id, limits).
- Create a throwaway **sandbox repo** with a few intentionally flawed PRs.

**Done when:** `pytest` runs green on an empty test, and the sandbox repo has 3 open PRs.

## Phase 1: Thin vertical slice (day 1-2)

Goal: PR opened -> one LLM reviewer -> comment appears on the PR.

Tasks:
1. GitHub Action triggered on `pull_request` (`opened`, `synchronize`).
2. Fetch the PR diff and metadata.
3. Single prompt: "review this diff", structured output (Pydantic): `file`, `line`, `severity`, `category`, `message`.
4. Post one summary comment.
5. Add a diff-size guard (skip or truncate with a notice above a limit).

**Done when:** opening a PR in the sandbox repo produces a review comment, and a re-push updates it rather than duplicating it.

*Why first:* it proves the hardest integration (GitHub auth, diff parsing, posting) with the least logic. Everything later is incremental.

## Phase 2: Context and tools (day 2-3)

Goal: the reviewer can look beyond the diff.

Tasks:
1. A **context node** before the agents. It builds: changed files, PR description, and a repo file tree.
2. Read-only tools: `read_file`, `grep`, `find_definition`. No write or shell tools.
3. Parse the diff into per-file hunks and map comments to valid diff line positions (GitHub rejects inline comments on lines outside the diff).
4. Post **inline review comments** plus a summary, as a `COMMENT` review (never `REQUEST_CHANGES`).
5. Add lint and test results as extra context if cheap (README promises this).

**Done when:** the reviewer correctly cites a function defined in a file the PR did not touch.

## Phase 3: Evals (day 3-4)

Goal: be able to measure quality before adding complexity.

Tasks:
1. Build a golden set of 20-30 PRs (real or synthetic) with labeled expected issues and labeled "clean" PRs.
2. Runner that replays each PR through the graph offline (no GitHub posting).
3. Metrics: precision (primary), recall, comments per PR, cost and latency per PR.
4. Save results as a versioned JSON report, so runs are comparable.

**Done when:** `make eval` prints a baseline for the phase 2 reviewer.

*Why before multi-agent:* otherwise you can't tell whether the next phases help.

## Phase 4: Parallel agents, aggregator, verifier (day 4-6)

Goal: the multi-agent design from the plan, measured against the baseline.

Tasks:
1. Split into **security** and **quality** agents with distinct rubrics, run in parallel via LangGraph `Send`.
2. **Aggregator node:** deterministic dedup (file + line range + category), then an LLM merge and rank pass.
3. **Verifier node:** a second call tries to refute each finding. Drop findings it refutes.
4. **Confidence score:** combine verifier result, cross-agent agreement, and severity. Threshold decides post, demote to summary, or drop.
5. Re-run evals. Keep a change only if precision does not drop.
6. Add docs and testing agents one at a time, each gated by the same eval check.

**Done when:** eval report shows precision at or above the phase 3 baseline with an acceptable cost per PR, and the README claims match the report.

## Phase 5: Webhook, queue, durable graph (week 2)

Goal: leave GitHub Actions and run as a service.

Tasks:
1. GitHub App with minimal permissions (read contents and PRs, write PR reviews).
2. FastAPI webhook endpoint: verify HMAC, return 200, enqueue to ARQ.
3. **Idempotency** by `X-GitHub-Delivery`. **Supersede** in-flight jobs on a new push to the same PR.
4. ARQ worker running the same graph.
5. LangGraph **Postgres checkpointer** for crash recovery.
6. Retries with backoff, GitHub rate-limit handling, per-PR cost cap.

**Done when:** killing the worker mid-review and restarting finishes the review once, with no duplicate comments.

## Phase 6: Memory and feedback loop (week 3)

Goal: the agent learns from this team.

Tasks:
1. Schema: `findings`, `feedback` (resolved/dismissed), `rules`, plus a pgvector column for embeddings.
2. Index repo code with tree-sitter (function/class chunks) into pgvector for retrieval.
3. Store every agent output as an event row (cheap, queryable log).
4. Collect feedback via `pull_request_review_comment` and thread-resolved events.
5. Inject (a) team rules and (b) similar past dismissed findings into agent prompts to suppress known noise.
6. Re-run evals to confirm memory improves or maintains precision.

**Done when:** a finding type that was dismissed before is measurably suppressed in a replay.

## Phase 7: Human in the loop (week 3-4)

Goal: borderline findings get a human decision.

Tasks:
1. LangGraph `interrupt()` after the aggregator for medium-confidence findings.
2. Approval surface: start with GitHub itself (a draft review or a label/comment command like `/repopilot approve`). Slack or a small UI only if needed.
3. Resume the graph on the human's response, and record the decision in memory.
4. Timeout policy: if nobody responds in N hours, demote to summary only.

**Done when:** a paused review resumes after a restart and posts only approved findings.

## Cross-cutting (every phase)

- **Security:** agents are read-only; PR text is treated as untrusted; never execute PR code; secrets only in env/Actions secrets.
- **Observability:** trace every node from phase 2 onward; log tokens and cost per review.
- **Tests:** unit tests for diff parsing and line mapping, aggregator dedup, and webhook signature verification. Mock the LLM in unit tests.
- **Docs:** update the README status sections as phases finish, and only claim metrics that the eval report shows (per README rule).

## Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Noisy comments | Precision-first evals, verifier, demote/drop low confidence |
| Inline comment positions rejected by GitHub | Dedicated diff-position mapper with tests |
| Cost blowups on large PRs | Diff-size guard, per-PR token cap, chunk and prioritize |
| Prompt injection via PR content | Read-only tools, no execution, untrusted-input framing |
| Scope creep into infra | Phases 1-4 stay in Actions; infra only after evals exist |

## Open decisions (decide by the start of phase 4)

- Model per agent (cost versus quality), and whether to use a cheaper model for the verifier.
- Target languages for the first release (affects tree-sitter grammars and tools).
- Approval channel for HITL (GitHub-native versus Slack).

## Backlog (not scheduled)

### Reusable workflow for other projects
Goal: adopt RepoPilot in any repo (Java or otherwise) with a few lines, and update the version in one place.

Today a project copies `.github/workflows/repopilot.yml` and pins its own `REPOPILOT_REF`. Instead:
1. Turn the workflow in this repo into a reusable workflow (`on: workflow_call`, with a `secrets: ANTHROPIC_API_KEY` input and an optional `ref` input).
2. Each project keeps a small caller file that triggers on `pull_request` and does `uses: saiabhinav75/repo-pilot/.github/workflows/review.yml@<tag or sha>`, passing the secret.
3. Version by tag (`v1`, `v1.1`), so a project upgrades by changing one tag.
4. Keep this repo public (or grant access) so other repos can call it; note the fork-PR limitation still applies.
5. Document adoption in the README: add the secret, add the caller file, open a PR.

Do this once a second project needs RepoPilot. Before that, the copy-one-file approach is enough.
