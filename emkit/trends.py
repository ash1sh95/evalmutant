"""Local report history and arithmetic on user-supplied cost observations."""

import argparse
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from statistics import median

from emkit import decode


def economics(rows):
    """Compare matched workload IDs. Passes are externally reviewed, never mutation counts."""
    groups = {}
    if not isinstance(rows, list) or not rows:
        raise ValueError("expected an array of observations")
    for row in rows:
        if not isinstance(row, dict) or not all(
            isinstance(row.get(k), str) and row[k].strip() for k in ("variant", "case")
        ):
            raise ValueError("each observation needs a variant and case")
        group = groups.setdefault(row["variant"], {})
        if row["case"] in group or type(row.get("passed")) is not bool:
            raise ValueError("duplicate case or missing boolean passed")
        cost, ms = (Decimal(str(row.get(k))) for k in ("cost_usd", "latency_ms"))
        if not all(v.is_finite() and 0 <= v < Decimal("1e20") for v in (cost, ms)):
            raise ValueError("expected finite nonnegative observations below 1e20")
        group[row["case"]] = (cost, ms, row["passed"])
    if any(g.keys() != next(iter(groups.values())).keys() for g in groups.values()):
        raise ValueError("variants must cover identical case IDs")
    results = []
    for name, group in groups.items():
        costs, latency, passes = zip(*group.values())
        n, total = sum(passes), sum(costs)
        results.append(
            {
                "variant": name,
                "cases": len(group),
                "passed": n,
                "total_usd": str(total),
                "median_ms": str(median(latency)),
                "usd_per_pass": str(total / n) if n else None,
            }
        )
    return results


def history(reports):
    from evalmutant import regressions

    previous = None
    for report in reports:
        if not isinstance(report, dict):
            raise TypeError("expected a JSON report")
        prior = previous if previous is not None else report
        new = regressions(prior, report)
        fixed = regressions(report, prior)
        yield {
            "probes": len(report["results"]),
            "caught": sum(r["status"] == "caught" for r in report["results"]),
            "new_survivors": len(new),
            "new_catches": len(fixed),
        }
        previous = report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=["cost", "history"])
    cli.add_argument("files", nargs="+", type=Path)
    args = cli.parse_args()
    try:
        values = [decode(path.read_text(encoding="utf8")) for path in args.files]
        if args.mode == "cost" and len(values) != 1:
            raise ValueError("provide one observations file")
        print(
            json.dumps(
                economics(values[0]) if args.mode == "cost" else list(history(values)), indent=2
            )
        )
    except (ValueError, TypeError, OSError, InvalidOperation) as e:
        print(f"evalmutant-trends: invalid observations or reports: {e}", file=sys.stderr)
        return 2
    return 0
