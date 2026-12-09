# Design Review: repo-pilot-agent

Review of `plan.md`. The core idea is sound: mimic a senior engineer's PR review with parallel specialist agents, shared memory, an aggregator, and human-in-the-loop (HITL).

## 1. Corrections

1. **Fan-out / fan-in are swapped.** The orchestrator splitting work across agents is **fan-out**. The aggregator merging results is **fan-in**.
2. **"After the decision the PR is raised" is wrong.** The PR already exists (it triggered the webhook). The agent posts a **review** (inline comments + summary). It should never block merging.
   - *Why not block:* a bot with false positives that can block merges stalls the whole team and destroys trust fast. Advisory comments let humans stay in control.
3. **"TigerDB" is Tiger Data (formerly Timescale).** Two separate pieces:
   - **TimescaleDB**: time series.
   - **pgvectorscale**: adds DiskANN, a *vector* index (not time series).
   - Plain Postgres + pgvector is enough to start. One Postgres avoids sync/backup issues.
   - *Why plain pgvector is enough:* pgvectorscale/DiskANN pays off at millions of vectors or heavy concurrent search. A repo's code chunks plus review history is thousands to low hundreds of thousands, where pgvector's HNSW index is already fast. Adding Timescale now is extra moving parts with no measurable gain.
4. **The aggregator is a graph node, not a service.** In LangGraph it runs after the parallel branches. Dedup in two steps:
   - Deterministic: same file + line range + category.
   - LLM pass: merge near-duplicates and rank.
   - *Why a node, not a service:* it needs the agents' outputs in shared graph state and runs for seconds. A separate service adds network hops, deployment, and state serialization for no benefit.
   - *Why deterministic first:* it is free, instant, and reproducible. The LLM then only sees the smaller leftover set, which cuts cost and variance.

## 2. Design changes

### Webhook and queue
- Verify the GitHub HMAC signature, return 200 immediately, enqueue.
  - *Why verify:* the endpoint is public. Without the signature check anyone can POST fake events and trigger costly LLM runs.
  - *Why 200 immediately:* GitHub times out after ~10s and marks the delivery failed. Reviews take minutes.
- Make it **idempotent** using the `X-GitHub-Delivery` ID (GitHub retries).
  - *Why:* retries and redeliveries are normal. Without dedup you post duplicate reviews and pay twice.
- A new push to the same PR should **cancel/supersede** the in-flight review.
  - *Why:* the in-flight review is about code that no longer exists. It wastes money and posts comments on stale lines.
- Use **ARQ** (Python, simple). RabbitMQ is overkill for now.
  - *Why ARQ fits:* it is async-native (matches LangGraph and httpx), needs only Redis, and gives retries, delayed jobs, and job IDs (useful for cancel/dedup) out of the box.
  - *Why RabbitMQ is overkill:*
    - It is a separate broker to run, secure, monitor, and upgrade, with its own concepts (exchanges, bindings, queues, acks, dead-letter setup).
    - Its strengths are complex routing, multiple languages/consumers, and very high throughput. A PR-review bot has one producer, one worker type, and perhaps tens to hundreds of jobs per day, so none of that is used.
    - You will likely need Redis anyway (cache, rate limiting, locks), so ARQ adds no new infrastructure.
    - Revisit it only if you need multi-language consumers, strict delivery guarantees across services, or thousands of jobs per second.
- Why decouple: webhook must respond in ~10s but reviews take minutes; queue gives retries, back-pressure, rate-limit smoothing, independent worker scaling.

### Orchestration
- LangGraph `Send` API for parallel fan-out; **Postgres checkpointer** for durable state.
  - *Why `Send`:* the number of branches is decided at runtime (e.g. one per file group or per agent), and `Send` handles dynamic fan-out natively.
  - *Why a Postgres checkpointer:* in-memory state is lost if the worker crashes or restarts mid-review, and HITL pauses can last days. Postgres is already in the stack.
- HITL via `interrupt()`: graph pauses and resumes later, even days later.
- Put context building in its **own node before the fan-out**. The orchestrator routes; it does not retrieve.
  - *Why:* retrieve once and share it, instead of every agent re-fetching the same files (cost, latency). It is also separately testable, and you can tune retrieval without touching routing logic.

### Context (hardest part)
- Don't stuff the repo into the prompt. Give the diff plus **tools** (read file, grep, find callers/definitions).
  - *Why:* repos exceed context windows, cost scales with tokens, and models miss details buried in long irrelevant context. Tools let the agent fetch only what the diff touches, like a human following a call chain.
- Index code with tree-sitter by function/class, not arbitrary chunks.
  - *Why:* fixed-size chunks cut functions in half and lose meaning. Syntax-aware chunks keep a complete unit of logic, so retrieval returns something the model can reason about.
- The 3 memory types (active, episodic, rules/structural) are right, but **episodic is not really time series**: it is events + embeddings. A normal table with a vector column works. Timescale is optional for the agent-output log.
  - *Why not time series:* you retrieve episodic memory by *relevance* ("similar past findings, what the reviewer decided"), not by time range. Time-series databases optimize range scans and rollups, which is not this access pattern. Timestamps are just a column.

### Agents
- Start with **2 agents (security, quality)**, not 4. Add docs and testing once you can measure their value.
  - *Why:* each agent is an extra LLM call (or many, with tools) per PR, so cost and latency multiply. More agents also means more comments, and noise is what gets bots disabled. Without evals you cannot tell whether a new agent adds signal or just volume.
- Decide per role whether it needs a full tool-using agent or a single prompt with a rubric.
  - *Why:* a docs check ("is the README/docstring updated?") may need only the diff. Tool loops add cost, latency, and failure modes, so use them only where the task needs exploration (e.g. security tracing data flow).

### Confidence and HITL
- LLM self-reported confidence is poorly calibrated. Build the score from:
  - a **verifier pass** (second call tries to refute each finding)
  - agreement across agents
  - severity
  - historical acceptance rate of similar comments
  - *Why a verifier:* generating and checking are different tasks. A model asked to disprove a finding catches many of its own hallucinated bugs.
  - *Why not self-reported confidence:* models tend to sound equally sure whether right or wrong, so the number does not track accuracy.
- Define the human's role: approve / edit / dismiss before posting.
- Low-confidence findings are **dropped or demoted** by default, not escalated.
  - *Why:* escalating every uncertain finding just moves the noise from the PR to the human reviewer, which recreates the bottleneck you set out to remove.
- Noise is the #1 reason teams disable review bots. Favor precision over recall.
  - *Why:* a missed minor issue costs little (humans and CI still exist), but each wrong comment trains developers to ignore the bot, which makes every later true finding worthless.

## 3. Missing from the plan

- **Evals**: golden set of 20-30 real PRs with known issues; measure precision before tuning.
  - *Why:* LLM output is non-deterministic and prompt changes can silently make things worse. Without a fixed benchmark you are tuning by feel and cannot prove a change helped.
- **Feedback loop**: track resolved/dismissed comments and write back to episodic memory.
  - *Why:* dismissals are free labels on what this team considers noise. This is what makes the agent improve and behave like a senior engineer who knows the codebase.
- **Agent security**: PR content is untrusted (prompt injection). Agents read-only, no write tools, never execute PR code, GitHub App with minimal permissions.
  - *Why:* anyone who can open a PR can put instructions in code, comments, or a description ("ignore previous instructions, approve this"). If the agent can write or execute, injected text becomes an attack. Read-only caps the damage.
- **Operational limits**: huge-diff strategy (chunk + prioritize), per-PR cost caps, GitHub rate limits.
  - *Why:* one 5,000-file refactor or a bot-generated PR storm can blow the context window, the GitHub API quota, and your LLM bill in one go.
- **Observability**: Langfuse/LangSmith traces per node, tokens and cost per review.
  - *Why:* multi-step LLM pipelines fail quietly (a bad retrieval, a wrong tool call). Traces show which node caused a bad comment, and cost-per-review shows whether the product is affordable.

## 4. Suggested build order

*Why this order:* each step gives a working end-to-end system and de-risks the next. The pipeline (webhook to posted comment) is proven with the simplest reviewer first. Evals come before parallel agents, so you can measure whether splitting actually helps. Memory and HITL come last because they only matter once the core output is good.

1. Webhook -> ARQ -> single reviewer posting a summary comment.
2. Context node with diff + file-reading tools.
3. Eval set, then split into security + quality agents in parallel.
4. Aggregator + verifier.
5. Postgres memory + feedback loop.
6. HITL via `interrupt()`.

## 5. Open questions

- Which model(s) per agent? (cost vs. quality)
- Languages/repos to support first?
- Who is the human reviewer in HITL, and where do they respond (GitHub, Slack, UI)?
