"""Local synthetic trace and aggregate metrics. Run after installing .[mlflow]."""

import tempfile
from pathlib import Path

import mlflow

from emkit import route
from emkit.mlflow import log_summary, trace_case
from evalmutant import audit


def run():
    with tempfile.TemporaryDirectory() as directory:
        tracking = "sqlite:///" + str(Path(directory) / "runs.db")
        mlflow.set_tracking_uri(tracking)
        exp = mlflow.create_experiment("synthetic", artifact_location=Path(directory).as_uri())
        mlflow.set_experiment(experiment_id=exp)
        with mlflow.start_run() as run:
            with mlflow.start_span(name="calculate_refund", span_type="TOOL") as span:
                span.set_inputs({"amount_cents": 12500})
                span.set_outputs({"result": "illustrative"})
            mlflow.flush_trace_async_logging()
            trace = mlflow.get_trace(span.trace_id)
            case = trace_case(
                trace, "synthetic", allowed_inputs={"calculate_refund": ["amount_cents"]}
            )
            report = audit([case], route)
            metrics = log_summary(report)
            actual = mlflow.get_run(run.info.run_id).data.metrics
            assert all(actual[k] == value for k, value in metrics.items())
            print(metrics)


if __name__ == "__main__":
    run()
