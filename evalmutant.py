"""Offline mutation testing for deterministic agent scorers."""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib
import json
import sys
from collections.abc import Callable
from decimal import Decimal, localcontext
from pathlib import Path
from typing import Any

from emkit import STRUCTURED, __version__, decode, exact, refund, route, structured, validate
from emkit.metric import NUMBER, check

__all__ = ["audit", "check", "mutations", "regressions"]

Record = dict[str, Any]
Scorer = Callable[[Record, Record], bool]
OPS = ("number", "drop_tool", "repeat_tool", "swap_tools", "extra_tool", "drop_field") + STRUCTURED


def _amount(text: str) -> str:
    """Increase by one, preserving grouping and decimal places."""
    with localcontext() as ctx:
        ctx.prec = len(text) + 4
        value = Decimal(text.replace(",", "")) + 1
        precision = len(text.partition(".")[2])
        return format(value, ("," if "," in text else "") + f".{precision}f")


def mutations(output: Record, operators: list[str], extra: str | None = None):
    """Produce independent changes. Mutations are probes, not ground truth."""
    if not isinstance(output, dict) or not output:
        raise ValueError("output must be a non-empty object")
    if not isinstance(operators, list) or not operators or any(op not in OPS for op in operators):
        raise ValueError(f"operators must be a nonempty list drawn from {OPS}")
    if len(operators) != len(set(operators)):
        raise ValueError("operators must be unique")
    validate(output, operators)
    tool_key = "calls" if "calls" in output else "tools"
    text, tools = output.get("text", ""), output.get(tool_key, [])
    if (
        not isinstance(text, str)
        or not isinstance(tools, list)
        or (tool_key == "tools" and not all(isinstance(t, str) and t for t in tools))
    ):
        raise ValueError("text must be a string; tools must be a list of nonempty strings")
    if "number" in operators:
        for i, match in enumerate(NUMBER.finditer(text)):
            edited = text[: match.start()] + _amount(match[0]) + text[match.end() :]
            yield f"number:{i}", dict(output, text=edited)
    for i, tool in enumerate(tools):
        if "drop_tool" in operators:
            yield f"drop_tool:{i}", {**output, tool_key: tools[:i] + tools[i + 1 :]}
        if "repeat_tool" in operators:
            yield f"repeat_tool:{i}", {**output, tool_key: tools[:i] + [tool] + tools[i:]}
        if "swap_tools" in operators and i and tools[i - 1] != tool:
            swapped = tools.copy()
            swapped[i - 1], swapped[i] = swapped[i], swapped[i - 1]
            yield f"swap_tools:{i - 1}", {**output, tool_key: swapped}
    if "extra_tool" in operators:
        if not isinstance(extra, str) or not extra.strip():
            raise ValueError("extra_tool requires an explicit tool name")
        added = extra if tool_key == "tools" else {"name": extra, "arguments": {}}
        yield "extra_tool:0", {**output, tool_key: tools + [added]}
    yield from structured(output, operators)
    if "drop_field" in operators:
        for key in sorted(output.keys() - {"text", "tools", "calls"}):
            yield f"drop_field:{key}", {k: v for k, v in output.items() if k != key}


def _check(score: Scorer, case: Record, output: Record, label: str) -> bool:
    def once():
        try:
            result = score(copy.deepcopy(case.get("expected", {})), copy.deepcopy(output))
        except Exception as exc:
            raise ValueError(f"{case['id']}/{label}: scorer raised {type(exc).__name__}") from exc
        if type(result) is not bool:
            raise ValueError(f"{case['id']}/{label}: scorer must return bool")
        return result

    result = once()
    if once() != result:
        raise ValueError(f"{case['id']}/{label}: inconsistent scorer decisions")
    return result


def audit(cases: list[Record], score: Scorer, *, include_outputs=False) -> Record:
    """Run only accepted baselines. Duplicate candidate outputs count once per case."""
    if not isinstance(cases, list) or not cases:
        raise ValueError("provide a nonempty JSON array of cases")
    seen_ids, rows = set(), []
    for case in cases:
        if (
            not isinstance(case, dict)
            or not isinstance(case.get("id"), str)
            or not case["id"].strip()
        ):
            raise ValueError("each case needs a string id")
        name = case["id"]
        if name in seen_ids:
            raise ValueError(f"duplicate id: {name}")
        seen_ids.add(name)
        base = case.get("output")
        if not isinstance(base, dict) or not isinstance(case.get("expected", {}), dict):
            raise TypeError(f"{name}: output and expected must be objects")
        json.dumps(base, allow_nan=False)
        if isinstance(case.get("operators"), list):
            validate(base, case["operators"])
        if not _check(score, case, base, "baseline"):
            raise ValueError(f"{name}: baseline rejected; fix the fixture or scorer first")
        probes = mutations(base, case.get("operators", []), case.get("extra_tool"))
        seen = set()
        for label, changed in probes:
            key = json.dumps(changed, sort_keys=True, allow_nan=False)
            if key in seen:
                continue
            seen.add(key)
            accepted = _check(score, case, changed, label)
            row = {"case": name, "mutation": label, "status": "survived" if accepted else "caught"}
            if include_outputs:
                row.update(before=base, after=changed)
            rows.append(row)
        if not seen:
            raise ValueError(f"{name}: no applicable mutations")
    survivors = sum(r["status"] == "survived" for r in rows)
    return {
        "cases": len(cases),
        "caught": len(rows) - survivors,
        "survived": survivors,
        "results": rows,
    }


def demo_score(expected: Record, output: Record) -> bool:
    return expected["tool"] in output["tools"] and "$" in output["text"]


def _load(spec: str) -> Scorer:
    module, sep, func = spec.partition(":")
    if not sep or not module or not func:
        raise ValueError("scorer format: module:function")
    sys.path.insert(0, str(Path.cwd()))
    scorer = getattr(importlib.import_module(module), func)
    if not callable(scorer):
        raise TypeError("scorer is not callable")
    return scorer


def regressions(previous: Record, current: Record) -> list[Record]:
    """Compare the same probes, not aggregate counts. Reject fixture drift."""
    if (
        not isinstance(previous, dict)
        or not current.get("fixture_id")
        or (previous.get("fixture_id") != current["fixture_id"])
    ):
        raise ValueError("fixture changed or baseline missing fixture_id; review and regenerate")

    def index(report):
        rows = report.get("results")
        if not isinstance(rows, list) or not rows:
            raise ValueError("missing baseline results")
        statuses = {}
        for row in rows:
            if not isinstance(row, dict) or not all(
                isinstance(row.get(k), str) for k in ("case", "mutation", "status")
            ):
                raise ValueError("invalid probe record")
            key = (row["case"], row["mutation"])
            if key in statuses or row["status"] not in ("caught", "survived"):
                raise ValueError("duplicate probe or invalid status")
            statuses[key] = row["status"]
        return statuses

    before, after = index(previous), index(current)
    if before.keys() != after.keys():
        raise ValueError("probe set changed; review and regenerate baseline")
    return [
        {"case": case, "mutation": mutation}
        for (case, mutation), status in after.items()
        if status == "survived" and before[case, mutation] == "caught"
    ]


COMMANDS = {
    "check": "emkit.metric",
    "handoff": "emkit.reliability",
    "parity": "emkit.parity",
    "sql": "evalmutant_sql.__main__",
}


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if not argv:
        argv = ["check"]
    if argv[0] in COMMANDS:
        return importlib.import_module(COMMANDS[argv[0]]).main(argv[1:])
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Start here: evalmutant check. Also: evalmutant parity | handoff | sql, each with --help.",
    )
    parser.add_argument("cases", help="JSON fixture path, 'refund' or 'demo'")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--ci",
        action="store_true",
        help="aggregate-only JSON; requires --baseline or --max-survivors",
    )
    parser.add_argument("--html", type=Path, help="write an offline interactive report")
    parser.add_argument("--markdown", type=Path, help="write a Markdown summary")
    parser.add_argument("--report", type=Path, help="save JSON separately from console output")
    parser.add_argument("--compare", help="second scorer: exact, route or module:function")
    parser.add_argument("--scorer", help="trusted Python module:function")
    parser.add_argument("--json", action="store_true", help="print machine-readable results")
    parser.add_argument("--show", action="store_true", help="include original and mutated outputs")
    parser.add_argument("--max-survivors", type=int, help="exit 1 if this budget is exceeded")
    parser.add_argument(
        "--baseline", type=Path, help="fail on newly surviving probes vs JSON report"
    )
    args = parser.parse_args(argv)
    try:
        if args.ci:
            if args.scorer not in (None, "route", "exact"):
                parser.error(
                    "--ci accepts only built-in scorers; use parity grade files for external scorers"
                )
            if args.max_survivors is None and not args.baseline:
                parser.error("--ci requires --baseline or --max-survivors")
            if args.show or args.html or args.markdown or args.report or args.compare:
                parser.error("--ci cannot be combined with detailed reports or --compare")
        if args.max_survivors is not None and args.max_survivors < 0:
            raise ValueError("max-survivors must be nonnegative")
        if args.cases == "demo":
            if args.scorer:
                raise ValueError("demo uses its own scorer; pass a fixture filename instead")
            cases = [
                {
                    "id": "invoice",
                    "output": {"text": "Total $1,424.95", "tools": ["billing"]},
                    "expected": {"tool": "billing"},
                    "operators": ["number", "drop_tool", "repeat_tool"],
                }
            ]
            score = demo_score
        else:
            if args.cases == "refund":
                cases = refund()
            else:
                if not args.scorer:
                    raise ValueError("--scorer is required for custom fixtures")
                cases = decode(Path(args.cases).read_text(encoding="utf-8"))
            score = resolve(args.scorer or "route")
        report = audit(cases, score, include_outputs=args.show)
        canonical = json.dumps(cases, sort_keys=True, allow_nan=False).encode()
        report["fixture_id"] = hashlib.sha256(canonical).hexdigest()
        if args.compare:
            other = audit(cases, resolve(args.compare))
            report["comparison"] = dict(other, scorer=args.compare)
        if args.baseline:
            previous = decode(args.baseline.read_text(encoding="utf-8"))
            report["regressions"] = regressions(previous, report)
        from emkit.reports import write_reports

        write_reports(report, args)
    except (
        ValueError,
        ImportError,
        AttributeError,
        OSError,
        TypeError,
        RecursionError,
        OverflowError,
    ) as exc:
        print(
            "evalmutant: invalid run; inspect privately without --ci"
            if args.ci
            else f"evalmutant: {exc}",
            file=sys.stderr,
        )
        return 2
    over_budget = args.max_survivors is not None and report["survived"] > args.max_survivors
    blocked = over_budget or bool(report.get("regressions"))
    if args.ci:
        print(
            json.dumps(
                {
                    "schema": "evalmutant.ci/1",
                    "engine": __version__,
                    "kind": "mutation",
                    "status": "BLOCK" if blocked else "CLEAR",
                    "cases": report["cases"],
                    "caught": report["caught"],
                    "survived": report["survived"],
                    "budget": args.max_survivors,
                    "regressions": len(report["regressions"]) if args.baseline else None,
                }
            )
        )
        return int(blocked)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for row in report["results"]:
            print(f"{row['status'].upper():9} {row['case']} / {row['mutation']}")
            if args.show:
                print("  -", json.dumps(row["before"]))
                print("  +", json.dumps(row["after"]))
        print(
            f"{report['cases']} {'case' if report['cases'] == 1 else 'cases'} | {report['caught']} caught | {report['survived']} survived"
        )
        for row in report.get("regressions", []):
            print(f"REGRESSED {row['case']} / {row['mutation']}")
        if args.compare:
            print(
                f"Comparison ({args.compare}): {other['caught']} caught | {other['survived']} survived"
            )
    return int(blocked)


def resolve(spec):
    builtins = {"route": route, "exact": exact}
    return builtins[spec] if spec in builtins else _load(spec)


if __name__ == "__main__":
    raise SystemExit(main())
