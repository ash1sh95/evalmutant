# Decision parity for JSON graders

When migrating a deterministic evaluator, replay known answers first. Then test neighboring inputs that should still pass or should now fail. This extends the saved-answer approach in [OpenAI's migration example](https://developers.openai.com/cookbook/examples/evaluation/moving-from-openai-evals-to-promptfoo). It does not replace model evaluation or establish an absence of competition.

## A concrete migration

The default suite starts with three synthetic JSON objects. For each candidate response Python uses `json.loads(raw) == expected`. The [Promptfoo](https://github.com/promptfoo/promptfoo) adapter parses the expectation as a JavaScript object and passes the unchanged response text to its local equals assertion. Both accept all three unchanged controls.

| Outcome vs. the strict policy | Probes |
|---|---:|
| Both correct | 51 |
| Both disagree with policy | 18 |
| Only Promptfoo correct | 4 |
| Only Python correct | 1 |
| Unresolved | 0 |

Example p0030 changes the ticket number by one. JavaScript number parsing collapses these adjacent integers. The separate [minimal cases](../examples/parity/ids.json) and [recorded decisions](../examples/parity/id-grades.json) show the changed numeric ID was accepted (p0006), but the corresponding changed string was rejected (p0018). For opaque IDs, consider maintaining a string type end to end. This is not a general ranking of either implementation. Cases are correlated and deliberately adversarial, not representative production samples.

## Reproduce

In a fresh environment from the repository root:

```sh
python -m emkit.parity demo --show --html parity.html
python -m emkit.parity demo --json
```

The first command shows synthetic values and creates a new local file. The demo uses [recorded votes](../emkit/promptfoo.json), not a live Promptfoo install. After installation the equivalent command is `evalmutant-parity demo`. The skill runner uses `python -I scripts/run.py parity demo` from the extracted skill directory.

For the actual adapter use Node 22.22.2 and npm. Only dependency installation requires registry access. Run in a disposable environment with no credentials. The adapter runs a local assertion, not an LLM.

```sh
npm ci --prefix examples/parity --ignore-scripts --omit=optional --no-audit --no-fund
python -m emkit.parity prepare | node examples/parity/replay.mjs > actual.json
diff -u emkit/promptfoo.json actual.json
python -m emkit.parity compare --right actual.json --show
python -m emkit.parity prepare --cases examples/parity/ids.json | node examples/parity/replay.mjs > short.json
diff -u examples/parity/id-grades.json short.json
python -m emkit.parity compare --cases examples/parity/ids.json --right short.json --show
```

## Connect your own graders

1. Use a small JSON array like `[{"id":"order","expected":{"amount":1}}]`. Run `python -m emkit.parity prepare --cases cases.json > probes.json`. Keep the case order and keys fixed. The suite is limited to 2,000 probes and 32 KiB per encoded expectation.
2. For each probe, parse the expected object and pass the output **as raw text** to the grader. Do not normalize that text: doing so can erase duplicate keys, malformed input and number syntax. Run twice with independent inputs. Python users can call `grade(plan(cases), callable, "grader-version")` from `emkit.parity`. Other runtimes can follow [the adapter](../examples/parity/replay.mjs).
3. Each grade file must copy the format and suite fields unchanged, provide a grader name and a rows array. Each row has an id and votes, e.g. `{"id":"p0000","votes":[true,true]}`. Use null for an execution error. A normal rejection is false. No model output or exception text belongs in grade files.
4. Run `python -m emkit.parity compare --cases cases.json --left old.json --right new.json --gate --html review.html`. Add `--json` for structured stdout. Missing, unstable or errored observations remain visible. Unknown IDs, duplicate rows, non-boolean votes and changed suite identifiers reject the input. The suite identifier detects accidental mixups, not forgery.

## Review the contract before gating

The default policy parses JSON with unique object keys, ignores object ordering and external whitespace, preserves array order and distinguishes boolean, integer and floating-point types. Python floating-point parsing is not a decimal oracle. A schema may legitimately treat 1 and 1.0 as equivalent. The strict grader is the same implementation as the default reference, so it is a control, not independent evidence.

Generate a review template with `python -m emkit.parity review --cases cases.json > labels.json`. Retain the format and suite fields. Add entries like `{"id":"p0008","accept":true,"reason":"Approved integral decimal representation"}` to overrides **only after checking the probe ID on that exact suite**. Pass the file with `--review labels.json`. A changed suite invalidates the review. Version reviews alongside fixture and grader changes. Review is a team convention, not an identity verification system.

Without --gate a valid report returns 0. With --gate:

| Exit | Meaning |
|---|---|
| 0 CLEAR | All candidate results meet policy and both records are complete and stable. |
| 1 BLOCK | Any known candidate violation, even if the baseline also fails or is missing. |
| 2 | Invalid input or output path. |
| 3 REVIEW | No known candidate violation but incomplete or conflicting votes. |

Two votes can reveal inconsistency, not prove determinism. Findings use shortest generated output per family and verdict, not exhaustive minimization. Repeated probes are not independent statistical trials. This module is for fixed JSON object contracts, not free-text similarity or model judges.

## Data handling

Use synthetic or approved fixtures only. The prepare command includes raw values. Reports omit response values and review reasons by default; IDs, paths, lengths and grader names remain visible. HTML embeds all report data locally. Do not publish reports containing sensitive names or values. Never execute an untrusted adapter. No external provider is needed for the default workflow.
