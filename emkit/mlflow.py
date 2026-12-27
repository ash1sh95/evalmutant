"""Explicit MLflow bridge. No tracking calls on import or during normal audits."""

from copy import deepcopy


def trace_case(trace, case_id, *, allowed_inputs):
    """Extract reviewed TOOL calls only. Reject unknown names and unapproved fields."""
    calls = []
    if trace is None:
        raise ValueError("provide a loaded MLflow trace")
    for span in sorted(trace.data.spans, key=lambda s: s.start_time_ns):
        if span.span_type != "TOOL":
            continue
        fields = allowed_inputs.get(span.name)
        if not isinstance(fields, (list, tuple, set)) or not isinstance(span.inputs, dict):
            raise TypeError("review TOOL names and provide field lists for each tool")
        if set(span.inputs) != set(fields):
            raise ValueError("tool input fields differ from reviewed list")
        calls.append({"name": span.name, "arguments": deepcopy(span.inputs)})
    if not calls:
        raise ValueError("trace has no TOOL spans")
    out = {"calls": calls}
    return {
        "id": case_id,
        "expected": deepcopy(out),
        "output": out,
        "operators": ["drop_tool", "repeat_tool", "change_arg", "drop_arg"],
    }


def log_summary(report):
    """Write aggregate metrics only, to the caller's already-active run."""
    import mlflow

    if mlflow.active_run() is None:
        raise ValueError("start an MLflow run explicitly before logging")
    metrics = {f"evalmutant.{k}": report[k] for k in ("cases", "caught", "survived")}
    if "regressions" in report:
        metrics["evalmutant.regressions"] = len(report["regressions"])
    mlflow.log_metrics(metrics)
    return metrics
