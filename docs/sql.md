# Counterexamples for text-to-SQL

An analyst supplies a reference query and plausible changes to synthetic data. A reviewer supplies a candidate, for example a proposed query from an AI assistant. No model, API or warehouse is required.

## Use your own query

Start with [orders.json](../evalmutant_sql/orders.json). Save a reviewed alternative as candidate.sql, then run:

```sh
python -m pip install .
evalmutant-sql demo --candidate candidate.sql --save counterexample.json
evalmutant-sql counterexample.json --json
```

Exit 0 means no difference on these worlds, 1 means a disagreement, and 2 means an input, execution or file error. The save path must not exist. The replay contains the queries and reduced data: never use customer records. Treat schema and SQL as trusted code. A statement-prefix check is not isolation. Do not pipe raw model outputs to this CLI.

## Fixture contract

- `schema`: one trusted CREATE TABLE statement per string. Declare relational constraints such as foreign keys and checks. Insert parents before children.
- `base`: table names mapped to arrays of rows in column order. `changes`: up to 32 named sets of additional rows. Every combination must satisfy your constraints. An invalid combination stops evaluation, never a silent pass.
- `reference` and `candidate`: deterministic SELECT statements in the selected dialect. Keep the business question alongside them. The default compares rows with duplicates, ignoring order and aliases but checking column count. Set `ordered: true` for ordered results with deterministic tie breaks.
- Use strings, nulls and finite numbers. Represent money as integer cents. Numeric equality is exact with Python semantics; cast engine-specific values to supported types. The result limit is 10,000 rows per query. This is a small-fixture testing tool, not a workload manager.

## Algorithm and limitations

For n changes, run the base plus n independent additions and n(n-1)/2 pairs. Use `--depth 1` to omit pairs. Every run uses a new in-memory database. After the first difference, greedily remove one input row at a time while the schema stays valid and the outputs still differ. Restart after each successful deletion. This reaches a single-row deletion fixed point, not necessarily a globally smallest example. The business reason for a mismatch can change during shrinking. Encode relevant invariants as constraints and review the replay.

The tool cannot establish that the reference is correct, prove equivalence, or cover unmodeled data. Physical row order, nulls, dialect differences, time zones and floating-point aggregation deserve separate fixtures. DuckDB and SQLite results are not evidence of Spark SQL compatibility.

## Reproduce the contrast set

```sh
python -m pip install '.[duckdb]'
python examples/sql/study.py sqlite | diff -u docs/sql-results.md -
python examples/sql/study.py duckdb | diff -u docs/sql-results.md -
```

The [13 candidates](../examples/sql/candidates.json) are a regression set: ten deliberately wrong queries and three intended equivalents, designed alongside the fixture. All agree on the base snapshot. Nine wrong queries diverge under single additions. A tenth needs a pair. No control diverges. Each engine compares 13 × 46 = 598 query/world pairs, excluding reduction trials. This is not a held-out estimate of accuracy.

Prior work: [Zhong, Yu and Klein, Semantic Evaluation for Text-to-SQL with Distilled Test Suites](https://aclanthology.org/2020.emnlp-main.29/). Here the emphasis is explicit domain examples and small, reviewable failure artifacts rather than automatic test database synthesis.
