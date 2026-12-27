# EvalMutant 1.0 · integration guide

Use synthetic fixtures first. Core requirements: Python 3.10+, standard library only. Optional integrations tested on Python 3.12. Install a local checkout with `python -m pip install .` or use the [release assets](https://github.com/ash1sh95/evalmutant/releases/tag/v1.1.0). Do not assume an identically named package on another registry is this release.

## Skill

The [Agent Skills format](https://agentskills.io/specification) is a directory with SKILL.md, scripts and references. Extract the release ZIP once. Its top-level directory is `evalmutant/`. Place that directory in the project's supported skills location, for example `.agents/skills/evalmutant/` for clients using .agents, or `.claude/skills/evalmutant/` for clients using .claude. Enable the skill according to your client. Clients must permit local Python execution. The skill is not an extension for every chat product.

Test the unpacked folder without pip or site packages:

```sh
python -I -S evalmutant/scripts/run.py refund --compare exact --show --html demo.html
```

Ask: “Use EvalMutant to audit my deterministic scorer on these synthetic fixtures. Explain one suspicious survivor, one acceptable change and a focused regression test. Do not call external services.”

The bundled runner works without a network connection. Your assistant may send content to its own provider; do not supply private traces. A custom Python scorer is executable code and is not sandboxed.

## JSON contract and output

See [refund.json](../emkit/refund.json). Cases have a unique id, a known-good output and explicit operators. Expected values are separate scoring inputs. Pass either a legacy list of tool names (`tools`) or ordered records (`calls`, each with a nonempty name and an arguments object). A call mutation never invokes a tool. Extra tools receive empty arguments. Use `fields` for structured values and `citations` for nonempty source ID strings.

Scalar mutations increase a number by one, toggle a boolean, suffix a string or replace null with a placeholder. Removing a nested list element shifts later indices. Equivalent candidate outputs count once per case. Missing optional fields and equivalent alternate routes can be valid. A citation change measures identifier sensitivity, not grounding. Use reviewed deterministic scorers for domain-specific contracts.

```sh
evalmutant refund --compare exact --report first.json --markdown summary.md --html report.html
evalmutant refund --scorer exact --report second.json
evalmutant-trends history first.json second.json
evalmutant refund --scorer exact --baseline first.json
```

The first run reports seven survivors; the second catches those seven. History compares adjacent reports in the given order, on the same fixture and probe set. Pin the engine version and review operator changes too. The primary scorer controls exit status; --compare is informational. --show embeds original and changed outputs in JSON and HTML. Without it the reports still include case names, paths and mutation labels. Markdown is aggregate only. Output files are overwritten; choose fresh paths.

## CI

Run from a trusted repository checkout with Python and the reviewed release installed. Replace the sample with your own fixture and adapter. Do not execute contributed Python scorers in a privileged job. Use a read-only token and no deployment credentials. Keep the approved baseline outside the change under review.

```yaml
- name: Check evaluator
  shell: bash
  run: |
    status=0
    evalmutant refund --scorer exact --max-survivors 0 --markdown "$RUNNER_TEMP/audit.md" || status=$?
    if test -f "$RUNNER_TEMP/audit.md"; then cat "$RUNNER_TEMP/audit.md" >> "$GITHUB_STEP_SUMMARY"; fi
    exit "$status"
```

For a nonzero accepted budget, prefer --baseline over just counting survivors. Exit 0 means the configured gate passed, 1 means over budget or new survivors, 2 means input or audit error. See the [working workflow](../.github/workflows/integrations.yml).

## MLflow

In the checkout, run `python -m pip install '.[mlflow]'` then `python examples/mlflow_local.py`. This creates a temporary SQLite tracking store, records a synthetic span, extracts a fixture, logs aggregate counts to a run, reads them back and drops the temporary directory. No workspace is needed.

```python
from emkit.mlflow import trace_case, log_summary
from evalmutant import audit
from emkit import route

case = trace_case(trace, "sample", allowed_inputs={"quote": ["units"]})
report = audit([case], route)
# Only inside an explicitly started, approved MLflow run:
log_summary(report)
```

Pass a reviewed MLflow Trace object, not an arbitrary trace ID. Only TOOL spans ordered by start time are used. Check exact tool names and top-level field names. Values, including nested values, are copied, not redacted: sanitize before import. Review that the recorded baseline was actually good. The adapter does not infer causal order among concurrent spans. A configured tracking backend can be remote. Only counts are sent by log_summary.

## Local MCP server

Install `python -m pip install '.[mcp]'` in a dedicated environment. Run `python examples/mcp_local.py` to test both tools with an MCP client. Register this stdio command using the absolute path to that environment's Python:

```json
{"mcpServers":{"evalmutant":{"command":"/absolute/path/to/venv/bin/python","args":["-I","-m","emkit.server"]}}}
```

The server exposes refund_comparison with no arguments and probe with a small cases array and either route or exact. It does not expose arbitrary scorer imports, file paths, model calls or SQL execution. Use locally on small synthetic examples, not as a public service.

## Compare cost and quality

Run `evalmutant-trends cost examples/costs.json`. Each variant must have one reviewed pass/fail outcome, a nonnegative cost in USD and latency in milliseconds per matching case. Cost per pass includes the spend on failed attempts. In this invented example the cheaper variant costs $0.006 per pass versus $0.005 for the larger variant. Zero passes yields null. These are supplied observations, not live prices or a statistical ranking.
