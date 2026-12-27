# A passing case can hide a wrong tool trace

The [original scorer](https://github.com/ash1sh95/databricks-agent-kit/blob/bb4863353dbf2572b3cc76aa5169ac043c3d562a/src/agent_kit/evals.py) checks required substrings and whether a named tool appears at least once. A question with no required tool places no restriction on the trace.

For this small, deterministic dataset the contract is stronger: exactly one call to the named tool, or none for an unsupported question. Adding that condition caught 15 more changes. It cannot validate the resulting amount.

## Reproduce

Run from the EvalMutant checkout with Python 3.10+ and Git. The clone requires network access; scoring does not.

```sh
git clone https://github.com/ash1sh95/databricks-agent-kit.git ../kit
git -C ../kit checkout bb4863353dbf2572b3cc76aa5169ac043c3d562a
PYTHONPATH=.:../kit/src:../kit python examples/kit_study.py > actual.json
diff -u docs/kit-results.json actual.json
```

The [adapter](../examples/kit_study.py) builds a fresh mock agent for each of the eight original questions. Each variant starts from the unedited answer. For unexpected calls it adds search to non-search traces and billing to search traces. The study changes every eligible numeric token, including incidental values. It does not hand-select only the errors that a new scorer can detect.

## Follow-up: applying the findings

Keep the original checkout for comparison or switch it to the revision below.
The updated scorer requires the exact ordered tools and the ordered nonnegative
USD values on the two fixed-format invoices. It catches 32/47 changes. The
15 survivors include row counts, job details and retrieval metadata. Not all
of these values should be frozen. Both studies use synthetic data.

```sh
git -C ../kit checkout 2d92cae66b3f5d1099ccd4c10495ac28f1d5ae15
PYTHONPATH=.:../kit/src:../kit python examples/kit_study.py --updated > updated.json
diff -u docs/kit-updated.json updated.json
```

## Where exact checking breaks

If two read-only tools can run in either order, validate multiplicity instead of ordering. If an agent can retry transient failures, define a retry budget. For numbers, compare the business field to an independent source such as a decimal sum over fixture rows. Avoid requiring exact equality on every token of a generated answer.

The separate [browser replay](https://ash1sh95.github.io/evaluation.html) uses three curated edits and an additional numeric check. Its examples illustrate the mechanism, not the totals in this study.
