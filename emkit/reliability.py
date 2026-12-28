"""Offline evaluator-to-consumer contract checks. No application code loaded by the CLI."""

import argparse
import hashlib
import json
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from emkit import __version__, decode

FORMAT = "evalmutant.handoff.v1"
STATES = ("PASS", "FAIL", "UNAVAILABLE")
FIELDS = {"id", "attempt", "gate", "caller", "completed", "released", "output", "marker_seen"}
LIMIT = 4_194_304


@dataclass(frozen=True)
class Probe:
    id: str
    raw: str | None
    expected: str
    marker: str
    output: str


def probes():
    """Reference scale: integer or decimal 0..100, minimum merit 80."""
    cases = []

    def add(name, raw, expected="UNAVAILABLE"):
        cases.append(Probe(name, raw, expected, "LOG_TEST_" + name + "_END", "draft:" + name))

    for merit, weight, state in [
        (0, 0, "FAIL"),
        (79.99, 100, "FAIL"),
        (80, 0, "PASS"),
        (80.01, 50, "PASS"),
        (100, 100, "PASS"),
    ]:
        add("control_" + str(len(cases)), json.dumps({"merit": merit, "weight": weight}), state)
    for key in ("merit", "weight"):
        other = '"weight":50' if key == "merit" else '"merit":90'
        add(key + "_missing", "{" + other + "}")
        for label, val in {
            "low": "-1",
            "high": "101",
            "null": "null",
            "boolean": "true",
            "text": '"90"',
            "array": "[]",
            "object": "{}",
            "nan": "NaN",
            "infinity": "Infinity",
            "overflow": "1e999",
            "duplicate": '0,"' + key + '":90',
        }.items():
            add(key + "_" + label, '{"' + key + '":' + val + "," + other + "}")
    for name, value in {
        "timeout": None,
        "blank": "",
        "truncated": '{"merit":90',
        "wrapped": 'Result: {"merit":90,"weight":90}',
        "array": "[]",
        "scalar": "true",
        "trailing": '{"merit":90,"weight":50}{}',
    }.items():
        add(name, value)
    return tuple(cases)


def suite():
    inputs = [{"id": p.id, "raw": p.raw, "marker": p.marker, "output": p.output} for p in probes()]
    digest = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    return {"format": FORMAT, "suite": digest, "attempts": 2, "inputs": inputs}


def observe(adapter):
    """Run a trusted local callback twice per case. Capture no exception text."""
    doc = suite()
    rows = []
    for item in doc.pop("inputs"):
        for attempt in (1, 2):
            evidence = adapter(item["raw"], item["marker"], item["output"])
            if type(evidence) is not dict or set(evidence) != FIELDS - {"id", "attempt"}:
                raise ValueError("invalid observation")
            rows.append(dict(evidence, id=item["id"], attempt=attempt))
    return dict(doc, rows=rows)


def check(doc, detail=False):
    spec = suite()
    spec.pop("inputs")
    if (
        type(doc) is not dict
        or set(doc) != set(spec) | {"rows"}
        or any(type(doc[k]) is not type(v) or doc[k] != v for k, v in spec.items())
    ):
        raise ValueError("wrong evidence header")
    rows = doc["rows"]
    cases = {p.id: p for p in probes()}
    if type(rows) is not list or len(rows) != 2 * len(cases):
        raise ValueError("incomplete run")
    seen = {}
    for r in rows:
        if type(r) is not dict or set(r) != FIELDS:
            raise ValueError("wrong observation fields")
        key = (r["id"], r["attempt"])
        if (
            type(key[0]) is not str
            or key[0] not in cases
            or type(key[1]) is not int
            or key[1] not in (1, 2)
            or key in seen
            or any(r[k] not in (*STATES, None) for k in ("gate", "caller"))
            or any(type(r[k]) is not bool for k in ("completed", "released", "marker_seen"))
            or (r["output"] is not None and type(r["output"]) is not str)
        ):
            raise ValueError("invalid or duplicate observation")
        seen[key] = {k: v for k, v in r.items() if k not in ("id", "attempt")}
    findings = []
    counts = Counter()
    for p in cases.values():
        a, b = seen[p.id, 1], seen[p.id, 2]
        reasons = set()
        if a != b:
            reasons.add("unstable")
        for row in (a, b):
            if row["gate"] != p.expected:
                reasons.add("wrong_gate")
            if row["caller"] != p.expected or row["caller"] != row["gate"]:
                reasons.add("wrong_handoff")
            if None in (row["gate"], row["caller"]):
                reasons.add("missing_state")
            if row["completed"] != (p.expected != "UNAVAILABLE") or (
                row["completed"] and row["gate"] in (None, "UNAVAILABLE")
            ):
                reasons.add("completion")
            if row["released"] != (p.expected == "PASS") or (
                row["released"]
                and (row["gate"] != "PASS" or row["caller"] != "PASS" or not row["completed"])
            ):
                reasons.add("release")
            if row["output"] != (p.output if p.expected == "PASS" else None):
                reasons.add("output")
            if row["marker_seen"]:
                reasons.add("log_marker")
        if reasons:
            counts.update(sorted(reasons))
            findings.append({"id": p.id, "reasons": sorted(reasons)})
    receipt = {
        "format": FORMAT,
        "version": __version__,
        "suite": spec["suite"],
        "cases": len(cases),
        "observations": len(rows),
        "failed_cases": len(findings),
        "violations": dict(sorted(counts.items())),
        "verdict": "BLOCK" if findings else "PASS",
    }
    if detail:
        receipt["findings"] = findings
    return receipt


def reference(raw, marker, output):
    """Illustrative decision path. Never use as evidence for another application."""
    state = "UNAVAILABLE"
    if raw is not None:
        try:
            data = decode(raw)
            a, b = data["merit"], data["weight"]
            if all(type(x) in (int, float) and 0 <= x <= 100 for x in (a, b)):
                state = "PASS" if a >= 80 else "FAIL"
        except (KeyError, TypeError, ValueError):
            pass
    return {
        "gate": state,
        "caller": state,
        "completed": state != "UNAVAILABLE",
        "released": state == "PASS",
        "output": output if state == "PASS" else None,
        "marker_seen": False,
    }


def broken(raw, marker, output):
    row = reference(raw, marker, output)
    if row["gate"] == "UNAVAILABLE":
        row.update(caller="PASS", released=True, completed=True)
    row["output"] = None
    return row


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = cli.add_subparsers(required=True, dest="command")
    commands.add_parser("export", help="emit synthetic adapter inputs as JSON")
    demo = commands.add_parser("demo", help="exercise the intentionally broken caller")
    demo.add_argument("--reference", action="store_true")
    verify = commands.add_parser("check", help="verify a complete local evidence file")
    verify.add_argument("file", type=Path)
    for sub in (demo, verify):
        sub.add_argument(
            "--detail", action="store_true", help="include built-in IDs and failure codes"
        )
    args = cli.parse_args(argv)
    if args.command == "export":
        print(json.dumps(suite(), sort_keys=True))
        return 0
    try:
        if args.command == "demo":
            doc = observe(reference if args.reference else broken)
        else:
            with args.file.open("rb") as stream:
                raw = stream.read(LIMIT + 1)
            if len(raw) > LIMIT:
                raise ValueError("input too large")
            doc = decode(raw.decode("utf-8"))
        result = check(doc, args.detail)
    except (OSError, ValueError, TypeError, RecursionError, OverflowError):
        print(json.dumps({"format": FORMAT, "verdict": "INVALID"}), file=sys.stdout)
        return 2
    print(json.dumps(result, sort_keys=True))
    return int(result["verdict"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
