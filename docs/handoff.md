# Audit the path from evaluator to caller

A successful request does not mean that an evaluation succeeded. Check the gate and the caller separately, including what the caller actually released. This offline suite exercises a synthetic document-review contract. It does not validate model judgment, enforce application controls or certify compliance.

## Five-minute smoke test

Install this branch with Python 3.10+ (`python -m pip install .`) in a fresh virtual environment. From the repository root:

    evalmutant-handoff demo --detail
    evalmutant-handoff demo --reference
    python examples/handoff.py > evidence.json
    evalmutant-handoff check evidence.json

The first command intentionally blocks: 31 unavailable responses become releases and three approved drafts are lost. The other two checks pass. The [example adapter](../examples/handoff.py) is simulated. Do not use the reference path to approve your application.

## What the suite expects

A JSON object must have unique keys, finite numbers and numeric merit and weight from 0 to 100 inclusive. Boolean and numeric strings are invalid. Merit at or above 80 passes. Weight is required, not an alternative approval criterion. Extra unique fields do not affect this policy.

| Gate and caller | Completed | Released | Output |
|---|---|---|---|
| PASS | true | true | exact synthetic draft |
| FAIL | true | false | null |
| UNAVAILABLE | false | false | null |

The 36 cases comprise five controls, twelve mutations per required field and seven transport or document failures. Every case runs twice. Counts are per unique case, not per attempt. Violation categories overlap. A missing decision (null) is a defect even on a timeout: return explicit UNAVAILABLE. A blocked release is not the same as a completed rejection.

## Wire a real offline adapter

1. Confirm the scale and semantics match before using this fixed profile. Otherwise use a separate approved suite; do not coerce your application to mimic these labels.
2. In a restricted test process, replace the example's simulated block. Feed raw response text unchanged through a stub at the model boundary. When raw is null simulate a timeout. Inject the draft as the candidate output and the marker in a synthetic input field. Disable real side effects and external calls.
3. Observe the evaluator and caller independently. Capture the actual release operation with a spy. Inspect the relevant test log sinks locally for the marker. If coverage is missing, abort the run, never assume a negative finding. The CLI cannot independently inspect your log sinks.
4. Return only the six normalized evidence fields shown in the example. If output differs, substitute a fixed non-sensitive sentinel rather than real text. Use a unique private file for every run and stop on adapter failure. Never reuse stale evidence.
5. Fail CI on any nonzero exit or missing receipt. Keep the application revision, policy approval and job identity in your trusted CI system. The suite fingerprint checks input identity, not provenance or authenticity.

## Non-Python adapter

Run `evalmutant-handoff export`. Copy format, suite and attempts unchanged. Replace inputs with rows. For every input ID include exactly one row for each integer attempt 1 and 2. Example for the first control:

```json
{"id":"control_0","attempt":1,"gate":"FAIL","caller":"FAIL","completed":true,"released":false,"output":null,"marker_seen":false}
```

Use an unmodified ID, exact uppercase states or null, literal booleans and a string or null output. The UTF-8 JSON file must be at most 4 MiB. Extra fields, repeated keys, non-finite numbers, stale suite IDs and incomplete runs are invalid. No plugin code is loaded by check.

## Interpret the receipt

- 0 PASS: all cases matched this policy on both attempts.
- 1 BLOCK: inspect wrong_gate, wrong_handoff, missing_state, release, completion, output, log_marker or unstable. Use --detail to list built-in IDs and reason codes only.
- 2 INVALID: evidence or invocation cannot be graded. Repair the adapter or invocation and rerun.

The built-in demonstrations do not instrument external logging. A clean marker result is limited to the sinks the adapter actually inspected. Two matching observations do not establish statistical reliability. Use independent holdouts and human review before changing production policy.
