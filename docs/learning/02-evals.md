# Note 2: Evals (testing AI behavior)

| | |
| --- | --- |
| **Goal** | Understand what an eval is, read an eval report, and add your own test case |
| **Time** | About 25 minutes to read, plus 15 to try the exercises |
| **Prerequisite** | [Note 1: How RepoPilot works](01-how-repopilot-works.md) |
| **Code** | `evals/` (harness), `evals/cases/` (test cases), `make eval` |

## TL;DR
- An **eval** is a **repeatable exam for AI behavior**: fixed examples with known answers, run through the AI, scored by the same rules every time.
- It turns "does this feel better?" into a **number you can compare** before and after a change.
- Our main number is **precision**: when the bot comments, how often is it right?
- The scoring method is itself a choice. We use keyword matching now, and professionals combine automatic scoring with human checks.

## Key questions this note answers
1. Why can't normal tests check an AI? ([The problem](#the-problem))
2. What exactly is an eval? ([Definition](#definition))
3. What are the three parts of RepoPilot's eval? ([Anatomy](#anatomy-of-repopilots-eval))
4. How is "correct" decided? ([The scorer](#3-the-scorer-grading))
5. What do precision and recall mean? ([The metrics](#the-metrics))
6. What do I do with a report? ([Using a report](#using-a-report))

---

## The problem
Regular code is predictable: `add(2, 2)` is always 4, so a unit test can check it. An AI gives different wording on different runs, and "good" is a matter of degree.

Suppose you tweak the prompt to make RepoPilot "less noisy". Did it improve? Trying one PR is like testing a car by driving around the block once. A change that fixes one case can quietly break five others.

> **Remember:** AI quality can't be judged from one example. You need many examples and a fixed way to score them.

## Definition
An **eval** (evaluation) has three steps:
1. A fixed set of inputs where **you already know the right answer**.
2. Run the AI on every input.
3. **Score** the outputs with the same rules each time.

Change the prompt, model or code, run again, and compare the scores.

### Unit test vs eval

| | Unit test | Eval |
| --- | --- | --- |
| Checks | The exact right answer | How good the behavior is, on average |
| Result | Pass or fail | A score, like "precision 80%" |
| Same input twice | Same output | Possibly different output |
| Uses the real AI | Usually a fake | Yes, that's the point |
| Costs money | No | Yes, a little |
| Command | `make test` | `make eval` |

> **Remember:** unit tests check your *code*. Evals check the AI's *judgment*. You need both.

---

## Anatomy of RepoPilot's eval
Think of an exam: questions, a student taking it, a grader.

### 1. The cases (the questions): `evals/cases/*.json`
Each file is a made-up PR with labels.
- **Buggy PRs** (`bug-*`) have a known problem. Example: `bug-sqli-hardcoded-secret` has a SQL injection, a hardcoded password and a crash when nothing is found.
- **Clean PRs** (`clean-*`) are correct code. The right answer is to say nothing.

Clean PRs matter: a bot that flags everything finds every bug but is useless. Clean PRs measure **false alarms**.

Each case has two lists:
- `expected`: problems a good reviewer **must** report (the answer key).
- `acceptable`: real extra issues that are fine to report. Not required, not penalized. Without this list, the scorer would wrongly call genuine extra findings mistakes.

### 2. The runner (taking the exam): `evals/run.py`
Sends each case through the same review graph production uses, but never posts to GitHub. Records findings, tokens, cost and time.

### 3. The scorer (grading): `evals/metrics.py`
The core question: **does this finding describe the same problem as a labeled one?** There is no single official answer, so these are the common methods:

| Method | A finding is correct when... | Strength | Weakness |
| --- | --- | --- | --- |
| **Keywords** (we use this today) | Same file, and the message mentions any of the label's keywords (e.g. "sql injection", "parameteriz") | Free, and you can see exactly why | Brittle: a right finding in other words counts as wrong |
| **Location match** | Same file, and the finding's line is inside the labeled line range | Free, wording doesn't matter | A different bug on nearby lines also matches, and models give imprecise line numbers |
| **LLM judge** | A second model call says it matches the label | Handles different wording, common for review bots | Costs a little, and the judge can be wrong |
| **Human review** | A person marks it right or wrong | The ground truth | Slow, doesn't scale |

**What professionals do:** combine them. An automatic score (location plus an LLM judge) runs on every change, and humans check a sample to confirm the automatic score can be trusted. Human labels are the real standard, and the automatic methods are approximations calibrated against them.

**Why we start with keywords:** it's the cheapest way to get a first baseline from 8 cases. The cost is that it can understate precision. If a "false positive" is actually right, add its wording to the case or list it under `acceptable`. Location matching and an LLM judge are planned upgrades.

> **Remember:** the scorer is part of the exam. A weak scorer gives misleading numbers, so spot-check what it marks wrong.

---

## The metrics
Worked example: the bot posts 10 comments, 8 are correct. The cases contain 6 planted problems, and it found 5.

| Metric | Formula | Example | Plain meaning |
| --- | --- | --- | --- |
| **Precision** | correct comments / all comments | 8/10 = **80%** | When the bot speaks, how often is it right? |
| **Recall** | problems found / problems that existed | 5/6 = **83%** | How many real problems did it catch? |
| False positive | | 2 wrong comments | A false alarm |
| False negative | | 1 missed problem | Shows as `MISSED:` in the report |
| Comments per PR | | | How chatty the bot is |
| Cost / latency per PR | | | What a review costs, how long it takes |

**The trade-off:** a bot that comments on everything has high recall and low precision. A bot that says almost nothing has high precision and low recall.

**For a PR bot, favor precision.** A missed minor issue costs little because humans and CI still exist. Each wrong comment teaches developers to ignore the bot, which makes later true findings worthless.

---

## Using a report
Run it (needs `ANTHROPIC_API_KEY` in the environment or `.env`; the 8 starter cases cost a few cents):

```
make eval
```

The report prints a summary and saves a JSON file in `evals/results/` (timestamp and model in the name, git-ignored by default).

Illustrative output shape (run it for real numbers; per your resume rule, quote only numbers a real report shows):

```
Model: claude-sonnet-5-5   cases: 8   errors: 0
  precision        85%
  recall           90%
  comments / PR    2.4
  false alarms on clean PRs  1/3
  cost / PR        $0.0200
```

### The improvement loop
1. Read each `FALSE POSITIVE:` line. Is the bot wrong, or right with an incomplete label? If right, add it to `acceptable`.
2. Read each `MISSED:` line. Is it subtle, or does the prompt need work?
3. Change **one** thing (a prompt line, the model, the effort setting).
4. Run again. Compare precision first, then recall, then cost.
5. Keep the change only if precision did not drop.

### Adding a case
Copy a file in `evals/cases/` and edit it:
- `files`: the code after the PR. `base_files`: the code before it, if the PR modifies an existing file. The diff is generated for you.
- `expected` and `acceptable`: the labels. Use `keywords` the model is likely to use.
- Best source: a real mistake RepoPilot made on a real PR. Turn it into a case so it can never silently get worse.

---

## Common traps

| Trap | What goes wrong | What to do |
| --- | --- | --- |
| Overfitting | You tune until the 8 cases pass, but only taught it those 8 | Keep adding new cases, hold some back that you never tune on |
| Too few cases | One case flipping moves precision a lot | Grow toward 20-30. Treat early numbers as rough |
| Run-to-run noise | The same prompt scores slightly differently twice | Run twice before believing a small change |
| Weak scorer | Right answers marked wrong | Hand-check a sample of marked-wrong findings |
| Bad labels | A wrong answer key gives a wrong score | Re-read your labels |
| Inconsistent labeling | "What counts as a problem" drifts | Decide a rule and stick to it |

## Cheat sheet
- **Precision** = right comments / all comments (our main number).
- **Recall** = problems found / problems that existed.
- **Clean PR** = correct code where the right answer is silence.
- `expected` = must report. `acceptable` = fine to report.
- Change one thing, rerun, keep it only if precision didn't drop.
- `make test` checks code. `make eval` checks AI judgment and costs cents.

## Self-test (answers below)
1. Why can't a normal unit test tell you whether a prompt change helped?
2. Why does the eval include clean PRs?
3. A bot posts 4 comments, 3 correct. There were 6 real problems, and it found 3. What are precision and recall?
4. A "false positive" in the report is actually a real bug you hadn't labeled. What do you do?
5. Why is keyword matching a weakness, and what do professionals add?
6. You tuned the prompt until all 8 cases passed. Why might the bot still be bad on real PRs?

<details>
<summary>Answers</summary>

1. AI output varies and "good" is a degree, not exact match. You need many examples and a score, not one pass or fail.
2. They measure false alarms. Without them, a bot that flags everything would look perfect on recall.
3. Precision 3/4 = 75%. Recall 3/6 = 50%.
4. Add it to `acceptable` (or `expected` if it should be required) so it isn't counted as a mistake, and add its wording to the keywords.
5. A correct finding phrased differently is marked wrong. Professionals add location matching and an LLM judge, with human spot-checks as the ground truth.
6. Overfitting: it may only have learned those 8 cases. Add new, different cases and keep a held-out set.
</details>

## Exercises
1. Open `evals/cases/clean-docs-typo.json`. Why does it have no `expected` entries? What would a false positive look like?
2. Run `make eval`. Find one `FALSE POSITIVE` or `MISSED` line and decide whether the bot or the label is at fault.
3. Write a new case from a bug you have made in your own code.
4. If precision is 100% and recall is 20%, would you ship? What about the reverse?

## Glossary

| Term | Meaning |
| --- | --- |
| Eval | A repeatable exam for AI behavior |
| Golden set | The fixed, labeled cases you test against |
| Label | The known right answer attached to a case |
| Ground truth | The human-verified answer key everything else is checked against |
| Precision | Of what the bot said, the share that was right |
| Recall | Of what was really wrong, the share the bot found |
| False positive | A wrong comment |
| False negative | A real problem that was missed |
| LLM judge | A second model call that grades whether a finding matches a label |
| Baseline | Your first score, which later changes are compared against |
| Regression | A change that makes the score worse |
| Overfitting | Tuning to the exam instead of to real life |

## Recap
Evals give you a fixed exam so changes can be measured, not guessed. RepoPilot's exam is 8 labeled PRs, a runner that replays them through the real graph, and a scorer that computes precision, recall, chattiness and cost. Precision comes first because wrong comments are what get a bot switched off. The scorer is the weakest link today, so spot-check it.

Back: [Note 1: How RepoPilot works](01-how-repopilot-works.md) · Index: [Learning notes](README.md)
