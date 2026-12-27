"""Offline reports. No external resources, raw traces are opt-in."""

import json
from importlib.resources import files
from pathlib import Path


def summary(report):
    counts = {}
    for row in report["results"]:
        op = row["mutation"].split(":", 1)[0]
        counts.setdefault(op, {"caught": 0, "survived": 0})[row["status"]] += 1
    lines = [
        "## EvalMutant · scorer audit",
        "",
        f"{report['cases']} cases · {report['caught']} caught · {report['survived']} survived",
        "",
        "| Change | Caught | Survived |",
        "| --- | ---: | ---: |",
    ]
    for key, row in counts.items():
        lines.append(f"| {key} | {row['caught']} | {row['survived']} |")
    if "comparison" in report:
        other = report["comparison"]
        lines.append(f"\nComparison: {other['caught']} caught · {other['survived']} survived")
    if "regressions" in report:
        lines.append(f"\nNew survivors: {len(report['regressions'])}")
    return "\n".join(lines) + "\n\nReview accepted edits. This is not model accuracy.\n"


def render(report, primary="primary"):
    data = json.dumps(dict(report, primary=primary), ensure_ascii=True, allow_nan=False)
    return (
        files("emkit")
        .joinpath("template.html")
        .read_text(encoding="utf8")
        .replace(
            "__REPORT__",
            data.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026"),
        )
    )


def write_reports(report, args):
    outputs = [p.resolve() for p in (args.report, args.markdown, args.html) if p]
    inputs = {Path(args.cases).resolve()}
    if args.baseline:
        inputs.add(args.baseline.resolve())
    if len(set(outputs)) != len(outputs) or inputs.intersection(outputs):
        raise ValueError("choose separate output paths, different from fixtures and baseline")
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    if args.markdown:
        args.markdown.write_text(summary(report), encoding="utf8")
    if args.html:
        name = args.scorer or ("route" if args.cases == "refund" else "demo")
        args.html.write_text(render(report, name), encoding="utf8")
