# Release notes

## 1.4.0 · One command

- Add `evalmutant check` and `from evalmutant import check`. Give it a metric and known-good answers; it lists the wrong answers the metric accepts. No fixture format to learn.
- Support DSPy metrics and `dspy.Example` directly, including numeric scores, passing thresholds and GEPA-style five-argument metrics.
- Run every tool from one command: `evalmutant check`, `parity`, `handoff` and `sql`. With no arguments it runs a demo. Existing commands still work.
- Install as a Claude Code plugin. The skill now does one job and is much shorter.
- Handoff checks from 1.3.0rc1 are included and remain experimental.

## 1.3.0rc1 · Evaluator handoff

- New offline handoff suite with explicit PASS, FAIL and UNAVAILABLE expectations, independent caller observations and repeatability checks.
- Reject incomplete, mismatched or duplicate evidence. Only built-in IDs, counts and reason codes are reportable.
- Run from the Python API, packaged CLI or bundled skill. Includes the 1.2 pilot changes.

## 1.2.0rc1 · Enterprise pilot

- The mutation CLI and trend reader now reject duplicate input keys and non-finite numbers rather than silently accepting ambiguous control files. Duplicate keys inside generated response strings remain valid test subjects.
- Add opt-in aggregate CI output and explicit gate requirements to both CLI audit paths. See [pilot guide](docs/pilot.md).

## 1.1.0 · Decision parity

- Generate paired JSON probes for equality graders. Check both against a strict policy or a suite-specific reviewed label file.
- Replay recorded Promptfoo 0.128.0 decisions offline or reproduce them with the locked Node adapter.
- Inspect individual findings in a standalone HTML report. Fail a CI gate on candidate violations or unresolved evidence.
- Add the parity runner to the offline skill. No changes to the 1.0 refund, SQL or Spark command formats.

## 1.0.0

- Test nested tool arguments, structured outputs and citation IDs without executing the recorded tools.
- Compare two scorers on the same probes. Export interactive HTML, Markdown summaries and machine-readable reports.
- Run the self-contained Agent Skill or optionally connect a local stdio MCP client.
- Convert approved MLflow TOOL spans to fixtures and log aggregate metrics to an explicit run.
- Compare report history and externally measured cost per passing example.
- Retain offline SQL counterexamples, Spark contract tests and legacy name-only fixtures. The key `calls` is now reserved for structured tool records. Rename unrelated fields with this key before upgrading.

The core CLI and fixture format are the v1 interface. MLflow, MCP and cost analysis are optional early integrations. This release does not evaluate live models or certify production readiness.
