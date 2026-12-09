# 2. What is an eval? (for beginners)

## The problem

Regular code is predictable: `add(2, 2)` always returns 4, so a unit test can check it. An AI model is different. Ask it the same question twice and you may get different answers, and "good" is a matter of degree.

Now suppose you tweak RepoPilot's prompt to make it "less noisy". Did it get better? You could try it on one PR and eyeball the result, but that's like testing a car by driving once around the block. A change that fixes one case may quietly break five others, and you will never notice.

## What an eval is

An **eval** (evaluation) is a repeatable test for AI behavior:

1. A fixed set of example inputs, where **you already know the right answer**.
2. Run the AI on every example.
3. **Score** the answers with the same rules each time.

You get numbers. Change the prompt, model or code, run again, and compare the numbers. Now "did it improve?" has an answer.

Think of it as an exam for your agent. The exam questions stay the same, so scores from different days can be compared.

### Unit test vs eval

| | Unit test | Eval |
| --- | --- | --- |
| Checks | Exact right answer | How good the behavior is, on average |
| Result | Pass or fail | A score, such as "precision 80%" |
| Same input twice | Same output | Maybe different output |
| Uses the real AI? | Usually a fake | Yes (that's the point) |
| Costs money? | No | Yes, a little |

You need both. Unit tests (`make test`) check your code. Evals (`make eval`) check the AI's judgment.

## The three parts of RepoPilot's eval

### 1. The cases (the exam questions)
Each file in `evals/cases/` is a made-up PR with labels:
- **Buggy PRs** (`bug-*`): code with a known problem, like `bug-sqli-hardcoded-secret`, which has a SQL injection, a hardcoded password and a crash when nothing is found.
- **Clean PRs** (`clean-*`): correct code, like a typo fix. The right answer is to say nothing.

Clean PRs matter a lot. A bot that flags everything finds every bug but is useless. Clean PRs measure false alarms.

Each case lists:
- `expected`: problems a good reviewer **must** report (the answer key).
- `acceptable`: real extra issues that are fine to report. Not required, and not penalized. (If you don't list real issues here, the scorer would wrongly call them mistakes.)

### 2. The runner (taking the exam)
`evals/run.py` sends each case through the same review graph used in production, but never posts to GitHub. It records the findings, the tokens used, the cost and the time.

### 3. The scorer (grading)
`evals/metrics.py` checks each finding against the labels. The core question is: **does this finding describe the same problem as a labeled one?** There is no single official answer, so here are the common methods and which one we use.

| Method | How it decides a finding is correct | Strength | Weakness |
| --- | --- | --- | --- |
| Keywords (**what we use today**) | Same file, and the message mentions any of the label's keywords (for example "sql injection" or "parameteriz") | Free, and you can read exactly why something was marked wrong | Brittle: a correct finding in different words counts as wrong |
| Location match | Same file, and the finding's line falls inside the labeled line range | Free, and wording doesn't matter | A different bug on nearby lines also matches, and models give imprecise line numbers |
| LLM judge | A second model call decides: "does this finding describe the same issue as this label?" | Handles different wording. Common for code-review bots | Costs a little, and the judge can be wrong, so you spot-check it |
| Human review | A person marks each finding right or wrong | This is the ground truth | Slow, and doesn't scale |

**What the professionals do:** they combine them. An automatic score (location plus an LLM judge) runs on every change, and humans check a sample to confirm the automatic score can be trusted. Human labels are the real standard. The automatic methods are approximations you calibrate against them.

**Why we start with keywords:** it's the cheapest way to get a first baseline from 8 cases. The cost is that it can understate precision. When you see a "false positive" that is actually right, add its wording to the case (or list it under `acceptable`). Upgrading to location matching and an LLM judge is a planned improvement.

## The numbers, explained with an example

Imagine an exam where RepoPilot posts 10 comments in total, and 8 of them are correct. Across all the cases there were 6 planted problems, and it found 5.

- **Precision** = correct comments / all comments = 8/10 = **80%**. "When the bot speaks, how often is it right?" Low precision means noise, and noise is why teams turn bots off. **This is our main number.**
- **Recall** = problems found / problems that existed = 5/6 = **83%**. "How many real problems did it catch?" Low recall means missed bugs.
- **False positive** = a wrong comment (a false alarm).
- **False negative** = a real problem it missed (shows up as `MISSED:` in the report).
- **Comments per PR** = how chatty the bot is.
- **Cost per PR** and **latency** = what each review costs and how long it takes.

Precision and recall pull against each other. A bot that comments on everything has high recall and low precision. A bot that comments on almost nothing has high precision and low recall. For a PR bot we favor precision: one missed minor issue costs little, but each wrong comment teaches developers to ignore the bot.

## How to run it

```
make eval
```

You need `ANTHROPIC_API_KEY` in your environment or `.env`. This calls the real API: with the 8 starter cases, expect a few cents. The runner prints a summary and saves a JSON report to `evals/results/` (named with a timestamp and model, so runs can be compared; that folder is git-ignored by default).

Example of the summary shape:

```
Model: claude-sonnet-5-5   cases: 8   errors: 0
  precision        85%
  recall           90%
  comments / PR    2.4
  false alarms on clean PRs  1/3
  cost / PR        $0.0200
```

(Illustrative only. Run it to get your real numbers. Per your resume rule, quote only numbers a real report shows.)

## Reading a report: what to do with it
1. Look at `FALSE POSITIVE:` lines. Is the bot actually wrong, or is it right and your labels incomplete? If right, add it to `acceptable`.
2. Look at `MISSED:` lines. Is the problem too subtle, or does the prompt need work?
3. Change one thing (a prompt line, the model, the effort setting). Run again. Compare precision first, then recall, then cost.
4. Keep the change only if precision didn't drop.

## How to add a case
Copy a file in `evals/cases/` and edit it. Give `files` the code after the PR (and `base_files` the code before it, if the PR modifies an existing file). The diff is generated for you. Then fill `expected` (and `acceptable`). Real mistakes from your own repos make the best cases: when RepoPilot gets something wrong on a real PR, turn it into a case so it can never silently get worse again.

## Common traps
- **Overfitting.** If you keep tuning the prompt until it aces these 8 cases, you may have only taught it these 8 cases. Keep adding new, different cases, and hold some back that you never tune against.
- **Too few cases.** 8 is a starter set. Results from 8 cases are noisy: one case flipping moves precision a lot. The plan calls for 20-30. Treat early numbers as a rough signal.
- **Noise between runs.** The same prompt can score slightly differently on two runs. Run twice before believing a small difference.
- **A weak scorer.** The scoring method is part of the exam. Keyword matching can mark right answers wrong, so check a sample of the marked-wrong findings by hand before trusting a low precision number.
- **Bad labels.** If the answer key is wrong, the score is wrong. Re-read your labels.
- **Measuring the wrong thing.** Precision and recall depend on what you label as "a problem". Be consistent.

## Glossary

| Term | Meaning |
| --- | --- |
| Eval | A repeatable exam for AI behavior |
| Golden set | The fixed, labeled cases you test against |
| Label | The known right answer attached to a case |
| Precision | Of what the bot said, the share that was right |
| Recall | Of what was really wrong, the share the bot found |
| False positive | A wrong comment |
| False negative | A real problem that was missed |
| Baseline | Your first score, which later changes are compared against |
| Regression | A change that makes the score worse |
| Overfitting | Tuning to the exam instead of to real life |
| LLM judge | A second model call that grades whether a finding matches a label |
| Ground truth | The answer key that humans verified, the standard everything else is checked against |

## Try it yourself
1. Open `evals/cases/clean-docs-typo.json`. Why does it have no `expected` entries? What would a false positive look like here?
2. Run `make eval` and find one `FALSE POSITIVE` or `MISSED` line. Decide: is it the bot's fault or the labels'?
3. Write a new case from a bug you have actually made in your own code.
4. Think: if precision is 100% but recall is 20%, would you ship this bot? What about the reverse?

Back: [1. How RepoPilot works](01-how-repopilot-works.md)
