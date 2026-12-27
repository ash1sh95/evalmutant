# Do your agent tool defaults agree with Spark?

The model can omit an optional argument. The framework must then reconstruct a Python value from the stored SQL default. Checking only that the tool call is valid JSON misses a type change at that boundary.

## Repeat the original comparison

Use a clean Python 3.12 environment and Java 21, starting in this repository. This runs on a local Spark process with synthetic data, no Databricks workspace or model calls.

```sh
python -m pip install '.[contracts]' -r examples/contracts/requirements.txt
git clone --filter=blob:none https://github.com/unitycatalog/unitycatalog.git /tmp/eval-uc
git -C /tmp/eval-uc checkout --detach cd78dda87e108e67d29c1b5cf3f58a733bf8879d
export PYTHONPATH=/tmp/eval-uc/ai/core/src
evalmutant-contracts --case interval/pos/carry/7
# Expected exit 1: the parser returns text rather than a duration.
evalmutant-contracts --out current.json --baseline examples/contracts/before.json
# Expected exit 0: 27 known mismatches, no new or changed mismatch.
```

The optional fixture imports the upstream AI source directly and uses the Databricks SDK's FunctionInfo objects. The published 0.8.0 OSS client is an import dependency in this isolated test environment, not the generated development client requested by upstream. This is not a full installation of Unity Catalog. CI compares a fresh run with the entire pinned before report, so an unexpected fix also requires review of the snapshot.

## What the experiment measures

Each case goes to two implementations. Spark 4.0.1 evaluates a typed expression in a separate column, avoiding implicit coercion between cases. The [Unity Catalog adapter](../evalmutant_contracts.py) calls process_function_parameter_defaults with an empty argument dictionary. Neither result is used to compute the other.

| Family | Cases | Original mismatches | Local patch mismatches |
|---|---:|---:|---:|
| Day-time interval | 81 | 27 | 0 |
| Odd and even binary hex lengths | 16 | 0 | 0 |
| Exact decimals | 5 | 0 | 0 |
| Escaped and Unicode strings | 5 | 0 | 0 |
| Boolean and null | 3 | 0 | 0 |

[Before](../examples/contracts/before.json) and [after](../examples/contracts/after.json) are generated outputs. The local change allows 1–9 fractional digits instead of 1–6 and slices the first six digits before zero padding and applying the sign. To reproduce the after report, make those two edits to the [interval parser](https://github.com/unitycatalog/unitycatalog/blob/cd78dda87e108e67d29c1b5cf3f58a733bf8879d/ai/core/src/unitycatalog/ai/core/utils/function_processing_utils.py#L506-L540), then run `evalmutant-contracts --out patched.json` and compare with after.json. The patch is not assumed to be merged upstream.

The interval grid crosses three signs (positive, negative inside quotes and negative outside), three digit patterns and nine precisions. Fractional digits beyond six are discarded rather than rounded. Nine sign/pattern pairs times three extra precisions explain the 27 mismatches. This is deliberately boundary-heavy coverage, not an estimate of failure frequency in production.

## Run another adapter

Pass `--adapter your_package:resolve_default` to load a trusted Python callable. It receives a frozen Case with id, family, literal and sql_type, and must return the decoded value. No baseline SQL is executed. The embedded corpus is fixed; do not load untrusted plugins. Only synthetic values belong in these reports.

- Exit 0: exact agreement, or no new or changed errors with a baseline.
- Exit 1: a blocking mismatch. Replay the ID with --case.
- Exit 2: the comparison was incomplete, an adapter raised, or the baseline was incompatible. A missing case or changed Spark result must never silently pass.

Comparisons distinguish booleans from integers, use exact signed microseconds and decimal values, and normalize bytes and bytearray. This does not test model quality, authorization, schema generation, the execution of a tool body, or any hosted runtime. A narrower CLI for checking scorer sensitivity and a separate SQL data mutation engine are described in the [main guide](../README.md).
