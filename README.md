[![EvalMutant: mutation testing for AI evaluations](docs/brand/evalmutant.png)](https://ash1sh95.github.io/evalmutant/)

**Does your eval metric notice wrong answers?** EvalMutant breaks answers you know are right, one small mistake at a time, and shows you which ones your metric still accepts.

```sh
uvx --from git+https://github.com/ash1sh95/evalmutant evalmutant
```

```text
Your metric caught 9 of 12 wrong answers.

Accepted as correct:
  lose_decimal   answer: '$12.50' -> '$1250'
  lose_decimal   answer: '-4.2%' -> '-42%'
  lose_minus     answer: '-4.2%' -> '4.2%'
```

No API key, no account, no dependencies.

## Test your own metric

```sh
pip install git+https://github.com/ash1sh95/evalmutant
```

```python
from evalmutant import check

print(check(metric, trainset))  # dspy.Example objects
print(check(metric, rows, outputs=["answer"]))  # plain dictionaries
```

It takes any `metric(example, prediction, trace=None)` that returns a bool or a number. Use it as a test:

```python
assert check(metric, rows, outputs=["answer"]).ok
```

Or from a shell: `evalmutant check my_module:metric examples.jsonl --outputs answer`. Add `--summary` in CI for counts without answer text.

## Before you run a DSPy optimizer

An optimizer trusts your metric. DSPy's built-in `answer_exact_match` ignores punctuation, so it scores `$1250` as a match for `$12.50`. When a scripted model gave that wrong answer, `BootstrapFewShot` kept it as a teaching example for the prompt.

Six known-good answers, 22 wrong versions, DSPy 3.5.1:

| Metric | Wrong answers caught | Missed changes |
| --- | ---: | --- |
| dspy answer_exact_match | 18/22 | lose_decimal (3), lose_minus (1) |
| dspy F1, any score drop | 18/22 | lose_decimal (3), lose_minus (1) |
| dspy F1, passing at 0.5 | 12/22 | add_not (1), add_one (2), lose_decimal (3), lose_minus (1), retract (3) |
| substring match | 16/22 | retract (6) |
| case-insensitive equality | 22/22 | none |

[Run it yourself](examples/dspy_metrics.py). These are examples we chose, not a benchmark. Ignoring punctuation is a normal convention for trivia-style answers; it is a problem when the answers are money or measurements.

## Use it from your coding agent

In Claude Code, as two separate prompts:

```text
/plugin marketplace add ash1sh95/evalmutant
```

```text
/plugin install evalmutant@evalmutant
```

Then ask: "Does my eval metric catch wrong answers?" The agent finds the metric, runs the check, and suggests the smallest fix. For other agents, use the [skill folder](skills/evalmutant) or the [ZIP](https://github.com/ash1sh95/evalmutant/releases/latest/download/evalmutant-skill.zip).

## What it does not tell you

- **Whether your metric is too strict.** Case-insensitive equality scores 22/22 above and would also reject a correct answer worded differently. Keep some of those in your tests.
- **Whether your model is accurate.** It tests the metric only.
- **Which misses matter.** Some edits may be fine for your use. You decide.

Your metric runs once per edit, as ordinary Python in your process. If it calls a model, each edit is a paid call. Only run metrics you trust.

## More tools

| Command | Use it to |
| --- | --- |
| `evalmutant parity` | [Compare two graders](docs/parity.md) before switching |
| `evalmutant handoff` | [Check that a failed evaluation isn't treated as a pass](docs/handoff.md) (experimental) |
| `evalmutant sql` | [Find data where two queries disagree](docs/sql.md) |

[Tool-call fixtures, baselines and studies](docs/reference.md) · [MLflow and MCP](docs/guide.md) · [Enterprise pilot guide](docs/pilot.md) · [Contributing](CONTRIBUTING.md)

## No monetization

EvalMutant is free and open source. I do not earn money from this project: no paid tiers, ads, donations or sponsorships. That is my commitment as maintainer and does not limit your rights under the [MIT License](LICENSE). See the [license notes](LICENSE-NOTES.md).
