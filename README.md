[![EvalMutant: mutation testing for AI evaluations. A violet ASCII cube with a single displaced orange block.](docs/brand/evalmutant.png)](https://ash1sh95.github.io/evalmutant/)

**Would your tests catch a wrong answer?** EvalMutant changes one detail in a known-good AI response and checks whether your scorer notices. The built-in demos need no API key, model call or live tool execution.

[**Try the interactive demo**](https://ash1sh95.github.io/evalmutant/) · [Download the Agent Skill](https://github.com/ash1sh95/evalmutant/releases/download/v1.1.0/evalmutant-skill.zip) · [Integration guide](docs/guide.md) · [Releases](https://github.com/ash1sh95/evalmutant/releases)

## What if your evaluator is unavailable but the application still approves?

**1.3 release candidate.** Exercise a synthetic document review workflow with 36 scenarios, twice each. The intentionally broken caller releases 31 unavailable cases and discards the output from three valid approvals. The evaluator itself is unchanged between demos.

```sh
python -m emkit.reliability demo --detail  # intentionally exits 1
python -m emkit.reliability demo --reference  # exits 0
```

Run from this checkout or install the candidate wheel. The stable 1.1 wheel does not include this command. [Connect a real caller](docs/handoff.md) · [Private CI guide](docs/pilot.md)

## Will a new grader still reject a wrong ticket ID?

Python rejected a change from `9007199254740992` to `9007199254740993`. Promptfoo 0.128.0 object equality accepted it. When both IDs were strings, both graders rejected the change. This is a numeric representation boundary, not a model benchmark.

[**Inspect the 74 decisions**](https://ash1sh95.github.io/evalmutant/parity/) or run from the source tree with Python 3.10+. No provider, npm install or API key needed for the recorded replay:

```sh
python -m emkit.parity demo --show --html parity.html
```

Open the local report. Across 74 synthetic probes the graders disagreed 5 times and **both differed from the strict reference on 18 more**. Decide which rules apply to your application before using the gate. [Reproduce the experiment, review labels or connect a grader](docs/parity.md).

## No monetization

EvalMutant is free and open source. I do not earn money from this project. I offer no paid tiers or subscriptions, run no ads, and accept no donations or sponsorships for EvalMutant.

This is my commitment as the maintainer. It does not limit anyone else’s rights under the [MIT License](LICENSE), including commercial use and redistribution. See the [license notes](LICENSE-NOTES.md).

## Right tool. Wrong refund.

The assistant calls the right tool but refunds $125.01 instead of $125.00. Switch scorers in the [interactive demo](https://ash1sh95.github.io/evalmutant/) to see which checks catch the extra cent.

![Three scorers catch 2, 4 and 9 of the same nine synthetic edits](docs/refund.gif)

| Scoring rule | Edits caught | What the result tells you |
| --- | ---: | --- |
| Route only | 2/9 | The tool name is correct even when the amount is wrong. |
| [Route + amount](scripts/build_demo.py) | 4/9 | The extra cent is caught, but the order ID can still be wrong. |
| Exact JSON | 9/9 | Every edit is caught. This is useful for fixed schemas but can reject valid alternatives. |

These counts measure sensitivity to the nine edits, not model accuracy.

## Quickstart

Use Python 3.10+ in a fresh virtual environment. Install the 1.1 release wheel, or run `python -m pip install .` from this source tree.

```sh
python -m pip install https://github.com/ash1sh95/evalmutant/releases/download/v1.1.0/evalmutant-1.1.0-py3-none-any.whl
evalmutant-parity demo --show --html decisions.html
evalmutant refund --compare exact --show --html refund.html
```

Open `decisions.html` for the grader comparison or `refund.html` for Route only versus Exact JSON. The playground adds the Amount scorer as a third option. The synthetic parity example intentionally reports BLOCK because the candidate misses a required check. Only `--gate` turns that finding into a nonzero exit code.

| What you have | Where to start |
| --- | --- |
| A coding assistant | Extract the [skill ZIP](https://github.com/ash1sh95/evalmutant/releases/download/v1.1.0/evalmutant-skill.zip) into its supported skills directory. Ask: “Use EvalMutant to compare the refund scorers and explain one missed change.” |
| A Python evaluator | [Bring your own scorer](#bring-your-own-scorer) or inspect the [structured fixture](emkit/refund.json). |
| Approved MLflow traces or an MCP client | [Optional integrations](docs/guide.md). |
| CI or release reviews | [Regression checks](#catch-regressions-even-when-the-total-stays-flat), offline HTML, Markdown and JSON reports. |
| SQL or Spark | Try the studies below. |

[Spark tool contracts](docs/contracts.md) · [SQL counterexamples](docs/sql.md) · [Agent evaluation study](docs/study.md) · [CI](https://github.com/ash1sh95/evalmutant/actions)

## What does a tool receive when an agent leaves out an argument?

Spark evaluates `INTERVAL '0 00:00:00.9999999' DAY TO SECOND` as 999,999 microseconds. A [pinned Unity Catalog Python parser](https://github.com/unitycatalog/unitycatalog/blob/cd78dda87e108e67d29c1b5cf3f58a733bf8879d/ai/core/src/unitycatalog/ai/core/utils/function_processing_utils.py#L506-L540) returned SQL text instead. A tool expecting a duration now gets a string.

EvalMutant compared 110 typed defaults against local Spark SQL. It found **27 failures from one precision boundary**, then replayed the same cases against a local patch. All 110 matched. [Reproduce the experiment](docs/contracts.md) or [inspect the failing inputs](examples/contracts/before.json). This tests a parser, not a deployed agent.

## Two queries agree on revenue. Which one double-counts orders?

Both say $100 on the base data. Add a second settled payment for an existing order and a join counts that order twice. EvalMutant finds the disagreement and removes unrelated rows until you have a small regression fixture.

```sh
git clone https://github.com/ash1sh95/evalmutant.git
cd evalmutant
python -m pip install .
evalmutant-sql demo --save witness.json
# Expected exit 1: this example deliberately includes a wrong query.
evalmutant-sql witness.json
```

```text
Base snapshot: match
9 of 46 worlds differ
First difference: second settlement
Reduced from 5 to 3 input rows
Reference: [[4400]] Candidate: [[8800]]
```

An attempted fix, `SUM(DISTINCT cents)`, passes every single change and fails when two different orders have the same total. [See all 13 curated queries](docs/sql-results.md). These are authored examples, not a model leaderboard. Use only reviewed SQL and synthetic data; this is not a sandbox.

## Test an agent scorer

<img src="docs/cover.jpg" alt="EvalMutant: one changed component in a cube" width="100%">

An agent reports **$1,425.95** instead of **$1,424.95**. The tool was right. The answer contains a dollar sign. Your test is green.

EvalMutant replays controlled mistakes through your own Python scorer. No model calls, framework dependencies or hosted service required.

## A second example: invoices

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
| `change_arg`, `drop_arg` | Change or remove one scalar leaf in `calls[i].arguments`, including nested dictionaries and arrays. |
| `change_field` | Change one scalar leaf in a structured `fields` object. |
| `drop_citation`, `change_citation` | Omit or edit a citation ID in `citations`. No documents are fetched. |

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
- Choose ordered `tools` names or structured `calls`, never both. The scorer decides what counts as an error. The engine does not establish factuality, verify citation entailment, simulate side effects or measure production reliability.

Run tests with `python -m unittest discover -s tests -v`. See [CONTRIBUTING.md](CONTRIBUTING.md) for the smallest useful contribution.

MIT · [Ashish Arun](https://ash1sh95.github.io/)
