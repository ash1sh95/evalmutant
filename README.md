# EvalMutant

**Would your agent eval pass a wrong answer?** Test the scorer by changing a single number, tool call, or output field in a known-good response.

<img src="docs/cover.jpg" alt="EvalMutant: one changed component in a cube" width="100%">

An agent reports **$1,425.95** instead of **$1,424.95**. The tool was right. The answer contains a dollar sign. Your test is green.

EvalMutant replays controlled mistakes through your own Python scorer. No model calls, framework dependencies or hosted service required.

## Try it in 30 seconds

Use Python 3.10 or later. No install is needed inside the checkout.

```sh
git clone https://github.com/ash1sh95/evalmutant.git
cd evalmutant
python -m evalmutant demo --show
```

```text
SURVIVED  invoice / number:0
  - {"text": "Total $1,424.95", "tools": ["billing"]}
  + {"text": "Total $1,425.95", "tools": ["billing"]}
CAUGHT    invoice / drop_tool:0
  - {"text": "Total $1,424.95", "tools": ["billing"]}
  + {"text": "Total $1,424.95", "tools": []}
SURVIVED  invoice / repeat_tool:0
  - {"text": "Total $1,424.95", "tools": ["billing"]}
  + {"text": "Total $1,424.95", "tools": ["billing", "billing"]}
```

**Survived** means the scorer accepted the edited response. **Caught** means it rejected it. Review survivors before changing a test: your contract may intentionally allow them.

## A real scorer, eight synthetic examples

I ran EvalMutant against the offline [Databricks Agent Kit](https://github.com/ash1sh95/databricks-agent-kit/tree/bb4863353dbf2572b3cc76aa5169ac043c3d562a). Both scorers passed all eight original outputs. Their behavior diverged when the tool trace changed.

| Edit | Probes | Original caught | With exact tool sequence |
| --- | ---: | ---: | ---: |
| Remove a tool | 7 | 7 | 7 |
| Repeat a tool | 7 | 0 | 7 |
| Append an unexpected tool | 8 | 0 | 8 |
| Change a number | 25 | 2 | 2 |
| **Total** | **47** | **9** | **24** |

An exact route solves a narrow problem. It still accepts changed amounts and can reject legitimate alternate routes. Some numbers describe retrieval scores rather than user-facing facts. These counts are **not** model accuracy or a benchmark ranking.

[Reproduce the study](docs/study.md) · [Explore three illustrative replays](https://ash1sh95.github.io/evaluation.html)

### What changed after the study

The [updated kit](https://github.com/ash1sh95/databricks-agent-kit/commit/2d92cae66b3f5d1099ccd4c10495ac28f1d5ae15)
checks both the trace and ordered invoice amounts. It caught **32 of 47** edits,
including eight additional dollar changes. Fifteen numeric edits still passed.
[Inspect every result](docs/kit-updated.json).

## Bring your own scorer

Start with a small [JSON fixture](examples/invoices.json) and a [scoring function](examples/scorers.py). Each case needs a unique string ID, a known-good output, and a list of operators. The optional expected object is never mutated.

```json
[
  {
    "id": "invoice",
    "expected": {"tools": ["billing"], "text": "Total $1,424.95"},
    "output": {"tools": ["billing"], "text": "Total $1,424.95"},
    "operators": ["number", "repeat_tool", "drop_tool"]
  }
]
```

```python
# checks.py
def grade(expected, actual):
    # A fixed template, not a recommendation to compare free-form prose verbatim.
    return actual.get("tools") == expected["tools"] and actual.get("text") == expected["text"]
```

```sh
python -m evalmutant examples/invoices.json --scorer examples.scorers:smoke --show
python -m evalmutant examples/invoices.json --scorer examples.scorers:exact --max-survivors 0 --json
# Save the JSON above as cases.json and the Python as checks.py:
python -m evalmutant cases.json --scorer checks:grade
```

Install locally with `python -m pip install .` to run the `evalmutant` command outside the checkout. From Python, use `from evalmutant import audit` and pass `audit(cases, grade)`.

| Operator | Change |
| --- | --- |
| `number` | Add one to each matched decimal in text independently, preserving precision and thousands separators. Assumes English number formatting. |
| `drop_tool`, `repeat_tool` | Remove or repeat one tool name at its recorded position. |
| `swap_tools` | Exchange adjacent, different tool names. |
| `extra_tool` | Append the name in the case's `extra_tool` property. No real tool executes. |
| `drop_field` | Remove one top-level output field other than text or tools. |

## Catch regressions even when the total stays flat

If a scorer starts catching duplicate calls but stops checking money, a count
budget alone can stay green. Compare individual probes on a fixed dataset:

```sh
# Once on a reviewed revision, save this report and commit it with the fixture.
python -m evalmutant examples/invoices.json --scorer examples.scorers:exact --json > baseline.json
# In CI, use the reviewed baseline, not one regenerated from the proposed scorer.
python -m evalmutant examples/invoices.json --scorer examples.scorers:exact --baseline baseline.json
```

New survivors exit 1 and appear under `regressions` in JSON. Changed fixtures,
missing probes and invalid baselines exit 2. Review changes to the mutation
operators separately: a probe label does not identify its implementation.

## CI and trust boundaries

- Exit **0** for a completed run within budget (informational by default), **1** above `--max-survivors`, **2** for invalid fixtures, scorer errors or rejected baselines. Use pinned fixtures with count budgets; review the JSON diff when the set changes.
- Each baseline and variant is scored twice on independent copies. A disagreement stops the run. This check does not prove determinism. Identical edited outputs are counted once per case.
- Scorers run as ordinary Python in your process. Only import trusted, side-effect-free functions. The built-in runner is offline; your scorer may not be. Use synthetic fixtures. Output text is omitted by default but case IDs, field names and scorer logs can still reveal data.
- The default model is an ordered list of tool **names** and text. It does not validate arguments, judge factuality, or simulate the effects of tool execution.

Run tests with `python -m unittest discover -s tests -v`. See [CONTRIBUTING.md](CONTRIBUTING.md) for the smallest useful contribution.

MIT · [Ashish Arun](https://ash1sh95.github.io/)
