"""Differential tests for the values delivered to AI tools when an argument is omitted."""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from dataclasses import asdict, dataclass
from datetime import timedelta
from decimal import Decimal
from importlib.metadata import version
from pathlib import Path


@dataclass(frozen=True)
class Case:
    id: str
    family: str
    literal: str
    sql_type: str


def corpus():
    """Generate only built-in expressions. Replay never executes SQL from a report."""
    for sign, outer, inner in (("pos", "", ""), ("neg", "", "-"), ("outer", "-", "")):
        for pattern, digits in (
            ("carry", "999999999"),
            ("tiny", "000000999"),
            ("mixed", "123456789"),
        ):
            for n in range(1, 10):
                yield Case(
                    f"interval/{sign}/{pattern}/{n}",
                    "interval",
                    f"INTERVAL {outer}'{inner}0 00:00:00.{digits[:n]}' DAY TO SECOND",
                    "interval day to second",
                )
    for n in range(1, 17):
        yield Case(f"binary/{n}", "binary", f"X'{'01aBCdEf12345678'[:n]}'", "binary")
    for n, number in enumerate(
        ("0.00", "-0.01", "9007199254740993.01", "99999999999999999999.99", "-123456789012345.67")
    ):
        yield Case(f"decimal/{n}", "decimal", number, "decimal(38,2)")
    for n, text in enumerate(("", "café", "O\\'Brien", "line\\nbreak", "path\\\\name")):
        yield Case(f"string/{n}", "string", f"'{text}'", "string")
    for n, value in enumerate(("TRUE", "FALSE", "NULL")):
        yield Case(f"boolean/{n}", "boolean", value, "boolean")


def encode(value):
    if isinstance(value, timedelta):
        return [
            "timedelta_us",
            (value.days * 86400 + value.seconds) * 1_000_000 + value.microseconds,
        ]
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("nonfinite Decimal")
        text = format(value, "f")
        if "." in text:
            text = text.rstrip("0").rstrip(".")
        return ["decimal", "0" if not value else text]
    if isinstance(value, (bytes, bytearray)):
        return ["binary", value.hex()]
    if value is None or type(value) in (bool, str, int):
        return [type(value).__name__, value]
    raise TypeError(f"unsupported output: {type(value).__name__}")


def unity(case):
    from databricks.sdk.service.catalog import (
        FunctionInfo,
        FunctionParameterInfo,
        FunctionParameterInfos,
    )
    from unitycatalog.ai.core.utils.function_processing_utils import (
        process_function_parameter_defaults,
    )

    param = FunctionParameterInfo(
        name="arg",
        position=0,
        type_name=case.family.upper(),
        type_text=case.sql_type,
        parameter_default=case.literal,
    )
    fn = FunctionInfo(
        catalog_name="demo",
        schema_name="contracts",
        name="example",
        input_params=FunctionParameterInfos(parameters=[param]),
    )
    return process_function_parameter_defaults(fn, {})["arg"]


def oracle(spark, cases):
    # Distinct columns avoid a UNION's implicit type coercion.
    for start in range(0, len(cases), 32):
        batch = cases[start : start + 32]
        columns = [f"CAST({c.literal} AS {c.sql_type}) AS c{i}" for i, c in enumerate(batch)]
        row = spark.sql("SELECT " + ", ".join(columns)).first()
        yield from row


def evaluate(cases, expected, adapter):
    rows = []
    for case, value in zip(cases, expected, strict=True):
        reference = encode(value)
        actual = encode(adapter(case))
        rows.append(
            {**asdict(case), "expected": reference, "actual": actual, "match": actual == reference}
        )
    if not rows or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("empty or duplicate case IDs")
    return rows


def regressions(rows, previous):
    def index(items):
        result = {row["id"]: row for row in items}
        if len(result) != len(items):
            raise ValueError("duplicate ID")
        return result

    new, old = index(rows), index(previous)
    if new.keys() != old.keys():
        raise ValueError("coverage changed; review the corpus before resetting the baseline")
    problems = []
    for name, row in new.items():
        prior = old[name]
        if any(row[k] != prior[k] for k in ("family", "literal", "sql_type", "expected")):
            raise ValueError(f"changed input or oracle: {name}")
        if not row["match"] and row["actual"] != prior["actual"]:
            problems.append(name)
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--case", help="replay one generated case ID")
    mode.add_argument("--baseline", type=Path, help="fail on new or changed mismatches")
    parser.add_argument("--adapter", default="unity", help="unity or trusted module:function")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    cases = [c for c in corpus() if args.case is None or c.id == args.case]
    if not cases:
        parser.error("unknown case ID")
    try:
        from pyspark.sql import SparkSession

        meta = {"adapter": args.adapter}
        if args.adapter == "unity":
            from unitycatalog.ai.core import __version__

            adapter = unity
            meta.update(uc_ai=__version__, sdk=version("databricks-sdk"))
        else:
            module, name = args.adapter.split(":")
            adapter = getattr(importlib.import_module(module), name)
        spark = (
            SparkSession.builder.master("local[2]")
            .appName("EvalMutant contracts")
            .config("spark.ui.enabled", "false")
            .config("spark.sql.ansi.enabled", "true")
            .config("spark.sql.parser.escapedStringLiterals", "false")
            .getOrCreate()
        )
        try:
            meta["spark"] = spark.version
            rows = evaluate(cases, oracle(spark, cases), adapter)
        finally:
            spark.stop()
        failures = [r for r in rows if not r["match"]]
        problems = [r["id"] for r in failures]
        if args.baseline:
            previous = json.loads(args.baseline.read_text(encoding="utf-8"))
            if (
                previous["runtime"]["spark"] != meta["spark"]
                or previous["runtime"]["adapter"] != meta["adapter"]
            ):
                raise ValueError("Spark version or adapter changed")
            problems = regressions(rows, previous["cases"])
        if args.out:
            args.out.write_text(
                json.dumps({"runtime": meta, "cases": rows}, indent=2) + "\n", encoding="utf-8"
            )
        print(f"{len(rows)} cases; {len(failures)} mismatches; {len(problems)} blocking")
        for family in sorted({r["family"] for r in rows}):
            group = [r for r in failures if r["family"] == family]
            if group:
                first = group[0]
                print(
                    f"{family}: {len(group)}; example {first['id']}: {first['expected']} != {first['actual']}"
                )
        if args.baseline and problems:
            print("Regressions:", ", ".join(problems))
        return int(bool(problems))
    except Exception as exc:  # noqa: BLE001 - adapter failures must not look like mismatch exit 1
        print(f"Experiment incomplete: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
