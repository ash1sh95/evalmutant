# EvalMutant 1.2.0rc1 | Enterprise pilot

**Decision:** trial it as an offline check for a deterministic JSON contract. Do not give this candidate sole control over production releases. The tool does not independently validate business labels, monitor live models, provide hosted access controls or certify compliance.

## First run

From the extracted bundle, use Python 3.10+ in a fresh virtual environment. The installation and built-in checks require no network, hosted service, application data or model credentials.

    python -m pip install --no-index evalmutant-1.2.0rc1-py3-none-any.whl
    evalmutant refund --scorer exact --max-survivors 0 --ci
    evalmutant-parity demo --ci

The first check passes. The second deliberately blocks with exit 1. Both output one JSON object. Treat a missing or malformed result as a failed run. The example tests the integration, not your organization's readiness.

## A pilot with one application team

1. Choose one deterministic output such as an invoice or routing decision. A domain owner and a reviewer agree on the required fields, types, permissible formatting and critical failure examples. Use synthetic cases with opaque IDs; reserve some for blind validation.
2. Pin the engine, old and new graders, test fixtures and policy review in a restricted repository. Separate label approval from changes to the grader. Changes to keys, numeric semantics or the policy require a fresh review.
3. Use the [parity guide](parity.md) to generate probes and run both graders locally in approved, separate jobs. The raw probe artifact includes expected and submitted values. Never place it in shared logs. Keep the original response text intact, including malformed JSON. Store detailed evidence only in the approved workspace.
4. Run the following from the same versioned workspace. The grade files must correspond to that exact suite. Remove the review argument if there are no approved overrides.

       evalmutant-parity compare --cases cases.json --left old.json --right new.json --review labels.json --ci

5. Have CI retain only the aggregate receipt and job status in shared logs. Keep a separate restricted record of input revisions, grader versions, reviewer, purpose, expiry, engine version and release decision. The receipt does not identify a run by itself. Use the organization's existing identity, approval, retention and audit systems.
6. Run alongside the normal review for at least two independent changes. Record how many actionable failures the team would have missed, false alarms, runtime, and time spent resolving findings. Do not enable blocking merely because the demo works.

## How the gate behaves

| Exit | Disposition | Action |
|---|---|---|
| 0 | CLEAR | Within the selected policy only. Normal release review still applies. |
| 1 | BLOCK | A candidate violates a reference decision or the mutation budget/baseline fails. Investigate in the restricted workspace. |
| 2 | Invalid | Repair configuration or inputs. Duplicate keys in control files are invalid. |
| 3 | REVIEW | Parity evidence is missing, unstable or errored with no known candidate violation. Rerun or request review. |

All nonzero exits should stop a blocking job. A known violation takes precedence over incomplete evidence. Never pipe the process through a command that discards the exit status. Record exceptions with an owner and expiry; do not automatically approve missing labels.

## Data boundaries and limitations

- CI mode prints a versioned, aggregate-only receipt, without case IDs, grader names, raw responses, field paths, reasons or suite fingerprints. It is not anonymization. Counts can be sensitive for small cohorts. Shell tracing, command arguments, third-party plugins and CI infrastructure are outside EvalMutant's control. Use neutral file names and restricted jobs.
- For mutations, --ci accepts built-in scorers only and requires --baseline or --max-survivors. For other scorers, produce grade files separately and use parity compare. Detailed reports and --show are intentionally incompatible with --ci. Normal mode retains names and paths; prepared probes and detailed reports may contain data.
- Run with minimal permissions and no network or credentials for the core checks. Do not execute unreviewed scorer modules. An agent client, MLflow backend or external adapter has its own data policy.
- The suite identifier detects accidental mismatches, not tampering. Only compare reports with trusted origins. Two votes can expose disagreement, not prove determinism. The strict reference is a control and should not be confused with an independent evaluator.

## Go / no-go

Require the team to reproduce a seeded failure, a healthy control, an incomplete run and an invalid fixture. Confirm every critical seeded case is caught, no prohibited values appear in shared logs, and another engineer can reproduce the decision. If results cannot be reproduced or the team sees no incremental value, keep the tool advisory or retire the trial. For rollback, restore the pinned previous build and its original workflow together; version 1.1 does not recognize --ci.
