"""Run reviewed SQL against small synthetic worlds. Not a SQL sandbox."""

from __future__ import annotations

import itertools
import json
import math
import re
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path


def demo():
    return json.loads(Path(__file__).with_name("orders.json").read_text(encoding="utf-8"))


def _connect(engine):
    if engine == "sqlite":
        db = sqlite3.connect(":memory:")
        db.execute("PRAGMA foreign_keys=ON")
        return db
    if engine != "duckdb":
        raise ValueError("engine must be sqlite or duckdb")
    import duckdb

    return duckdb.connect(":memory:", config={"threads": 1, "enable_external_access": False})


def _rows(tables):
    if not isinstance(tables, dict):
        raise TypeError("rows must map table names to arrays")
    for table, values in tables.items():
        if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", table) or not isinstance(values, list):
            raise ValueError("invalid table or row list")
        for row in values:
            if not isinstance(row, list) or not row:
                raise ValueError("rows must be nonempty arrays")
            for v in row:
                _scalar(v)
            yield table, row


def _scalar(v):
    if v is None or type(v) in (int, str) or (type(v) is float and math.isfinite(v)):
        return v
    raise ValueError("use finite numbers, strings or null; cast dates to text and money to cents")


def _result(db, query):
    if not isinstance(query, str) or not re.match(r"(?i)^\s*(select|with)\b", query):
        raise ValueError("expected a reviewed SELECT or WITH statement")
    text = query.strip().removesuffix(";")
    if ";" in text:
        raise ValueError("only one statement supported")
    cursor = db.execute(text)
    rows = cursor.fetchmany(10001)
    if len(rows) > 10000:
        raise ValueError("more than 10,000 result rows; use a smaller fixture")
    return len(cursor.description), [[_scalar(x) for x in row] for row in rows]


def _run(spec, rows, candidate, engine):
    with closing(_connect(engine)) as db:
        for ddl in spec["schema"]:
            db.execute(ddl)
        for table, values in rows:
            args = ",".join("?" for _ in values)
            db.execute(f'INSERT INTO "{table}" VALUES ({args})', values)
        if engine == "sqlite":
            db.execute("PRAGMA query_only=ON")
        width, expected = _result(db, spec["reference"])
        actual_width, actual = _result(db, candidate)
        if spec.get("ordered", False):
            same = expected == actual
        else:
            same = Counter(map(tuple, expected)) == Counter(map(tuple, actual))
        return {
            "match": same and width == actual_width,
            "expected": expected,
            "actual": actual,
            "columns": [width, actual_width],
        }


def _shrink(spec, rows, candidate, engine, result):
    """One-row deletion to a fixed point. Never accept an invalid world or a query error."""
    errors = (sqlite3.Error, ValueError, OverflowError)
    if engine == "duckdb":
        import duckdb

        errors += (duckdb.Error,)
    while rows:
        for i in range(len(rows)):
            trial = rows[:i] + rows[i + 1 :]
            try:
                outcome = _run(spec, trial, candidate, engine)
            except errors:
                continue
            if not outcome["match"]:
                rows, result = trial, outcome
                break
        else:
            break
    return rows, result


def compare(spec, candidate, *, engine="sqlite", depth=2):
    """Compare one candidate across all worlds; shrink the first mismatch."""
    if not isinstance(spec, dict) or not isinstance(spec.get("schema"), list) or not spec["schema"]:
        raise ValueError("supply a nonempty array of schema statements")
    if type(spec.get("ordered", False)) is not bool:
        raise ValueError("ordered must be a boolean")
    if depth not in (1, 2):
        raise ValueError("depth must be 1 or 2")
    changes = spec["changes"]
    if not isinstance(changes, dict) or len(changes) > 32:
        raise ValueError("changes must be an object with at most 32 named groups")
    base = list(_rows(spec["base"]))
    additions = {k: list(_rows(v)) for k, v in changes.items()}
    if any(not k.strip() or not v for k, v in additions.items()):
        raise ValueError("each change needs a name and at least one row")
    outcomes = []
    witness = None
    for size in range(depth + 1):
        for group in itertools.combinations(additions, size):
            rows = base + [row for name in group for row in additions[name]]
            outcome = _run(spec, rows, candidate, engine)
            outcomes.append({"changes": list(group), "match": outcome["match"]})
            if not outcome["match"] and witness is None:
                reduced, result = _shrink(spec, rows, candidate, engine, outcome)
                tables = {}
                for table, values in reduced:
                    tables.setdefault(table, []).append(values)
                replay = {
                    "schema": spec["schema"],
                    "reference": spec["reference"],
                    "ordered": spec.get("ordered", False),
                    "candidate": candidate,
                    "base": tables,
                    "changes": {},
                }
                witness = {
                    "changes": list(group),
                    "before": len(rows),
                    "after": len(reduced),
                    "replay": replay,
                    **result,
                }
    return {
        "engine": engine,
        "worlds": outcomes,
        "witness": witness,
        "differences": sum(not item["match"] for item in outcomes),
    }
