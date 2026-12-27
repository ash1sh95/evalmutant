"""Compare reviewed text-to-SQL outputs with a reference on synthetic data."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from .engine import compare, demo


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", help="trusted JSON path or demo")
    parser.add_argument("--candidate", type=Path, help="reviewed SQL file overriding fixture SQL")
    parser.add_argument("--engine", choices=["sqlite", "duckdb"], default="sqlite")
    parser.add_argument("--depth", type=int, choices=[1, 2], default=2)
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--save", type=Path, help="write the first reduced failure as a new fixture"
    )
    args = parser.parse_args(argv)
    errors = (ValueError, TypeError, KeyError, ImportError, OSError, OverflowError, sqlite3.Error)
    try:
        if args.engine == "duckdb":
            import duckdb

            errors += (duckdb.Error,)
        spec = (
            demo()
            if args.fixture == "demo"
            else json.loads(Path(args.fixture).read_text(encoding="utf-8"))
        )
        sql = args.candidate.read_text(encoding="utf-8") if args.candidate else spec["candidate"]
        report = compare(spec, sql, engine=args.engine, depth=args.depth)
        witness = report["witness"]
        if witness and args.save:
            with args.save.open("x", encoding="utf-8") as f:
                json.dump(witness["replay"], f, indent=2)
                f.write("\n")
    except errors as exc:
        print(f"evalmutant-sql: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("Base snapshot:", "match" if report["worlds"][0]["match"] else "different")
        print(f"{report['differences']} of {len(report['worlds'])} worlds differ")
        if witness:
            print("First difference:", " + ".join(witness["changes"]) or "base")
            print(f"Reduced from {witness['before']} to {witness['after']} input rows")
            print("Reference:", witness["expected"], "Candidate:", witness["actual"])
            print("Rows:", json.dumps(witness["replay"]["base"]))
        else:
            print("No difference found. This is not a proof of equivalence.")
    return int(witness is not None)


if __name__ == "__main__":
    sys.exit(main())
