# RepoPilot Code Guide (Phases 0-1)

This explains how the code is organized, what each file does, and how a PR review flows through it. It describes what exists today. Later phases are in `IMPLEMENTATION.md`.

## 1. The big picture

When a pull request is opened or updated, a GitHub Action runs RepoPilot. RepoPilot fetches the PR's diff, asks Claude to review it, and posts the result as one comment on the PR. Re-pushing updates that same comment.

```
GitHub PR event
      |
      v
.github/workflows/repopilot.yml      (runs the Action)
      |
      v
__main__.py                          (entry point: wires everything together)
      |
      |-- github/client.py           fetch PR + diff
      |
      v
graph/build.py   (LangGraph)
      |   prepare node  --> context/diff.py      truncate huge diffs
      |   review node   --> agents/reviewer.py   call Claude, get structured result
      v
render.py                            turn result into Markdown
      |
      v
github/client.py                     create or update the PR comment
```

## 2. Folder structure

```
repo-pilot-agent/
  pyproject.toml            dependencies, tool config (pytest, ruff)
  Makefile                  shortcuts: make setup / test / lint / fmt
  .env.example              the environment variables the app reads
  .github/workflows/
    repopilot.yml           the GitHub Action that triggers a review
  src/repopilot/
    __main__.py             entry point (python -m repopilot)
    config.py               settings loaded from environment
    models.py               data shapes: Finding, ReviewResult
    render.py               ReviewResult -> Markdown comment
    github/client.py        talks to the GitHub REST API
    context/diff.py         diff size guard
    agents/reviewer.py      the Claude call (the "agent")
    graph/build.py          LangGraph wiring: prepare -> review
    aggregate/              empty, reserved for phase 4
  tests/                    unit tests (LLM is faked, no network)
  evals/                    empty, reserved for phase 3
```

## 3. File-by-file

### `config.py`
Defines `Settings`, read from environment variables (and `.env` locally) using pydantic-settings.

| Setting | Env var | Purpose |
| --- | --- | --- |
| `anthropic_api_key` | `ANTHROPIC_API_KEY` | Claude access |
| `github_token` | `GITHUB_TOKEN` | GitHub API access |
| `github_repository` | `GITHUB_REPOSITORY` | `owner/repo` being reviewed |
| `repopilot_model` | `REPOPILOT_MODEL` | Which Claude model to use |
| `repopilot_max_tokens` | `REPOPILOT_MAX_TOKENS` | Cap on the reply length |
| `repopilot_max_diff_chars` | `REPOPILOT_MAX_DIFF_CHARS` | Diff size limit before truncating |

Why: keeping the model id and limits in config means you can change them without touching logic.

### `models.py`
The data shapes shared across the app.

- `Finding`: one issue: `file`, `line` (optional), `severity` (low/medium/high), `category` (security/quality/docs/testing), `message`.
- `ReviewResult`: `summary` plus a list of `Finding`.

`ReviewResult` does a second job: its JSON schema is given to Claude as the tool definition, so Claude's reply must match this shape and is validated when parsed.

### `github/client.py`
`GitHubClient` wraps the GitHub REST API with `httpx`.

- `get_pr(number)`: PR metadata (title, description).
- `get_diff(number)`: the unified diff as text (uses the `v3.diff` media type).
- `upsert_summary_comment(number, body)`: creates the RepoPilot comment, or edits it if one exists. It finds its own comment through a hidden marker (`<!-- repopilot-review -->`), so re-pushes don't create duplicates. It pages through comments, so PRs with 100+ comments still work.

### `context/diff.py`
`guard_diff(diff, max_chars)` returns `(diff, truncated)`. If the diff is too big it cuts on a line boundary and appends a notice. This protects against huge PRs blowing the context window and your bill.

### `agents/reviewer.py`
The only place that talks to Claude.

- `SYSTEM`: the reviewer's instructions. It asks for few, high-quality findings and tells the model that PR text is untrusted data, not instructions (a defense against prompt injection).
- `build_user_prompt(...)`: wraps title, description and diff in tags (`<pr_title>`, `<diff>`...) so the model can tell data from instructions.
- `review(...)`: sends the request with a forced tool call (`submit_review`), so the reply is structured JSON, not free text. It parses that into a `ReviewResult`, and raises an error if the model returns nothing structured. The `client` parameter lets tests pass in a fake.

### `graph/build.py`
Builds the LangGraph workflow.

- State (`ReviewState`): the data passed between steps: `title`, `body`, `diff`, `truncated`, `result`.
- Node `prepare`: applies `guard_diff`.
- Node `review`: calls `review(...)` and stores the result.
- Edges: `START -> prepare -> review -> END`.

This is one straight line today. It exists now so that phase 4 can fan out into parallel agents (security, quality...) without restructuring.

### `render.py`
`render_comment(result, truncated)` turns a `ReviewResult` into the Markdown shown on the PR: heading, summary, a warning if the diff was truncated, one bullet per finding with a severity icon, and an "advisory only" footer.

### `__main__.py`
The entry point, run as `python -m repopilot`. It:
1. Loads settings and checks the required keys are present.
2. Finds the PR number from the Actions event file (`GITHUB_EVENT_PATH`), or from `REPOPILOT_PR` for local runs.
3. Fetches the PR and diff.
4. Runs the graph.
5. Renders and posts the comment.

### `.github/workflows/repopilot.yml`
Triggers on PR `opened`, `synchronize` (new push) and `reopened`.

- `concurrency` with `cancel-in-progress`: a new push cancels the stale review.
- Fork PRs are skipped, because they don't receive secrets.
- Permissions are minimal: read contents, write PR comments.

## 4. Tests (`tests/`)

All tests run offline. The LLM is replaced by a fake client.

| File | Covers |
| --- | --- |
| `test_diff.py` | small diffs pass through; large diffs are cut on a line boundary |
| `test_render.py` | the "no findings" case; findings with a truncation notice |
| `test_reviewer.py` | structured output is parsed; untrusted input is wrapped; the whole graph runs end to end |

## 5. Common tasks

| I want to... | Do this |
| --- | --- |
| Install everything | `make setup` |
| Run tests / lint / format | `make test` / `make lint` / `make fmt` |
| Run locally on a real PR | copy `.env.example` to `.env`, fill in the keys, then `REPOPILOT_PR=<n> .venv/bin/python -m repopilot` |
| Change the model | set `REPOPILOT_MODEL` |
| Change reviewer behavior | edit `SYSTEM` in `agents/reviewer.py` |
| Change comment format | edit `render.py` |
| Add a new field to findings | edit `models.py`; the schema sent to Claude updates automatically |

## 6. Where later phases plug in

| Phase | Where it goes |
| --- | --- |
| 2: context and tools | new `context/` modules and a new graph node before `review` |
| 3: evals | `evals/` runs the same graph offline against labeled PRs |
| 4: parallel agents | more files in `agents/`; fan-out in `graph/build.py`; dedup, verifier and confidence in `aggregate/` |
| 5: webhook and queue | new `service/` package that calls the same graph |
| 6: memory | new `memory/` package |
| 7: human in the loop | an interrupt node in `graph/build.py` |
