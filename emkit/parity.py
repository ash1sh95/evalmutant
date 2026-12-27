"""Decision parity for deterministic graders, with an explicit JSON contract."""

import argparse
import json
import math
import sys
from importlib.resources import files
from pathlib import Path

from emkit import __version__, decode, exact

VERSION = "evalmutant.parity/1"
POLICY = "strict-json/1"
EXAMPLES = [
    {"id": "refund", "expected": {"amount": 1, "approved": False, "currency": "USD"}},
    {"id": "ticket", "expected": {"ticket": 9007199254740992, "priority": 0}},
    {"id": "contact", "expected": {"name": "Renée", "codes": [1, 2], "note": None}},
]


def encode(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":"))


def accepts(expected, raw):
    """Reference policy: unique members, strict scalar types, order-free objects."""
    try:
        return exact(expected, decode(raw))
    except (ValueError, OverflowError):
        return False


def native(expected, raw):
    try:
        return json.loads(raw) == expected
    except ValueError:
        return False


def _variants(value):
    if isinstance(value, bool):
        yield "bool-as-number", str(int(value))
        yield "flip", encode(not value)
    elif isinstance(value, int):
        yield "increment", str(value + 1)
        yield "decimal", f"{value}.0"
        yield "exponent", f"{value}e0"
        yield "number-as-text", encode(str(value))
        if value in (0, 1):
            yield "number-as-bool", encode(bool(value))
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("non-finite value")
        if value.is_integer():
            yield "integer", str(int(value))
        yield "float-as-text", encode(str(value))
    elif isinstance(value, str):
        yield "space", encode(value + " ")
        yield "case", encode(value.swapcase())
        if value.isascii() and value.isdigit() and len(value) <= 64:
            yield "next-id", encode(str(int(value) + 1).zfill(len(value)))
    elif isinstance(value, list):
        yield "reverse", encode(value[::-1])
        yield "append", encode([*value, None])
    elif isinstance(value, dict):
        yield "reverse-keys", encode(dict(reversed(value.items())))
    if value is None:
        yield "empty", '""'
    else:
        yield "null", "null"


def _edits(obj, path=""):
    """Render replacement tokens without normalizing duplicate keys or exponents."""
    for family, raw in _variants(obj):
        yield family, path, raw
    if not isinstance(obj, (dict, list)):
        return
    mapping = isinstance(obj, dict)
    left, right = ("{", "}") if mapping else ("[", "]")
    items = list(obj.items()) if mapping else list(enumerate(obj))
    prefixes = [encode(k) + ":" if mapping else "" for k, _ in items]
    parts = [prefixes[i] + encode(v) for i, (_, v) in enumerate(items)]
    for i, (k, v) in enumerate(items):
        pointer = path + "/" + str(k).replace("~", "~0").replace("/", "~1")
        before, after = parts[:i], parts[i + 1 :]
        yield "omit", pointer, left + ",".join(before + after) + right
        if mapping:
            other = "true" if v is None else "null"
            pair = [prefixes[i] + other, parts[i]]
            yield "duplicate-last-correct", pointer, left + ",".join(before + pair + after) + right
        for family, subpath, raw in _edits(v, pointer):
            yield family, subpath, left + ",".join(before + [prefixes[i] + raw] + after) + right


def plan(cases):
    if not isinstance(cases, list) or not cases:
        raise ValueError("expected nonempty case array")
    probes, ids = [], set()
    for case in cases:
        if not isinstance(case, dict) or set(case) != {"id", "expected"}:
            raise ValueError("each case requires id and expected")
        name, obj = case["id"], case["expected"]
        if not isinstance(name, str) or not name.strip() or name in ids or not name.isprintable():
            raise ValueError("expected unique printable case IDs")
        if not isinstance(obj, dict) or not obj:
            raise ValueError("expected must be a nonempty JSON object")
        ids.add(name)
        raw = encode(obj)
        if len(raw) > 32768:
            raise ValueError("use small, synthetic fixtures under 32 KiB")
        seen = set()
        edits = [
            ("control", "", raw),
            ("padding", "", " " + raw + "\n"),
            ("truncated", "", raw[:-1]),
        ]
        for source in (edits, _edits(obj)):
            for family, path, output in source:
                if output in seen:
                    continue
                seen.add(output)
                if len(probes) >= 2000:
                    raise ValueError("split the suite: maximum 2000 probes")
                probes.append(
                    {
                        "id": f"p{len(probes):04}",
                        "case": name,
                        "family": family,
                        "path": path,
                        "expected": raw,
                        "output": output,
                    }
                )
    return {"format": VERSION, "probes": probes}


def _identity(suite):
    # A content identifier for accidental fixture drift, not authentication.
    import hashlib

    return hashlib.sha256(encode(suite["probes"]).encode()).hexdigest()


def grade(suite, scorer, name):
    """Call a trusted Python grader twice, on fresh inputs. Never store exceptions."""
    rows = []
    for probe in suite["probes"]:
        votes = []
        for _ in range(2):
            try:
                result = scorer(decode(probe["expected"]), probe["output"])
            except Exception:  # noqa: BLE001 - errors are unresolved, never a failed grade
                result = None
            votes.append(result if type(result) is bool else None)
        rows.append({"id": probe["id"], "votes": votes})
    return {"format": VERSION, "suite": _identity(suite), "grader": name, "rows": rows}


def export(suite):
    return dict(suite, suite=_identity(suite))


def _index(suite, record):
    if (
        not isinstance(record, dict)
        or record.get("format") != VERSION
        or record.get("suite") != _identity(suite)
    ):
        raise ValueError("wrong format or changed probe suite")
    if (
        not isinstance(record.get("grader"), str)
        or not record["grader"].strip()
        or not record["grader"].isprintable()
    ):
        raise ValueError("expected a printable grader name")
    if not isinstance(record.get("rows"), list):
        raise ValueError("expected rows array")  # noqa: TRY004 - input validation
    allowed = {p["id"] for p in suite["probes"]}
    index = {}
    for row in record["rows"]:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("id"), str)
            or row["id"] not in allowed
            or row["id"] in index
        ):
            raise ValueError("duplicate or unknown result id")
        votes = row.get("votes")
        if (
            not isinstance(votes, list)
            or len(votes) != 2
            or any(v is not None and type(v) is not bool for v in votes)
        ):
            raise ValueError("expected two boolean or null votes")
        index[row["id"]] = (
            "error" if None in votes else "unstable" if votes[0] != votes[1] else votes[0]
        )
    return index


def review_file(suite):
    return {"format": VERSION, "suite": _identity(suite), "overrides": []}


def _overrides(suite, review):
    if review is None:
        return {}
    if (
        not isinstance(review, dict)
        or set(review) != {"format", "suite", "overrides"}
        or review.get("format") != VERSION
        or review.get("suite") != _identity(suite)
        or not isinstance(review.get("overrides"), list)
    ):
        raise ValueError("invalid review or changed probe suite")
    known = {p["id"] for p in suite["probes"]}
    decisions = {}
    for r in review["overrides"]:
        if (
            not isinstance(r, dict)
            or set(r) != {"id", "accept", "reason"}
            or not isinstance(r["id"], str)
            or r["id"] not in known
            or r["id"] in decisions
            or type(r["accept"]) is not bool
            or not isinstance(r["reason"], str)
            or not r["reason"].strip()
            or not r["reason"].isprintable()
        ):
            raise ValueError("each override needs a unique probe id, boolean accept and reason")
        decisions[r["id"]] = r
    return decisions


def compare(suite, left, right, show=False, review=None):
    a, b = _index(suite, left), _index(suite, right)
    overrides = _overrides(suite, review)
    rows = []
    for p in suite["probes"]:
        k = p["id"]
        l, r = a.get(k, "missing"), b.get(k, "missing")
        want = accepts(decode(p["expected"]), p["output"])
        if k in overrides:
            want = overrides[k]["accept"]
        if type(l) is not bool or type(r) is not bool:
            verdict = "unresolved"
        elif l == r:
            verdict = "agree" if l == want else "shared_miss"
        else:
            verdict = "regression" if l == want else "recovery"
        row = {key: p[key] for key in ("id", "case", "family", "path")}
        row.update(left=l, right=r, want=want, verdict=verdict)
        if k in overrides:
            row["reviewed"] = True
            if show:
                row["reason"] = overrides[k]["reason"]
        row["bytes"] = len(p["output"].encode())
        if show:
            row.update(expected=p["expected"], output=p["output"])
        rows.append(row)
    counts = {
        v: sum(row["verdict"] == v for row in rows)
        for v in ("agree", "shared_miss", "recovery", "regression", "unresolved")
    }
    misses = sum(type(x["right"]) is bool and x["right"] != x["want"] for x in rows)
    status = "BLOCK" if misses else "REVIEW" if counts["unresolved"] else "CLEAR"
    return {
        "format": VERSION,
        "suite": _identity(suite),
        "policy": POLICY,
        "left": left["grader"],
        "right": right["grader"],
        "status": status,
        "planned": len(rows),
        "reviewed": len(overrides),
        "candidate_misses": misses,
        "counts": counts,
        "results": rows,
    }


def summary(report):
    lines = [
        f"# Decision parity: {report['status']}",
        "",
        f"{report['left']} → {report['right']} · {report['planned']} probes",
        "",
        " · ".join(f"{k}: {v}" for k, v in report["counts"].items()),
        "",
        (
            f"Candidate misses: {report['candidate_misses']}. Policy: {report['policy']}. "
            f"Reviewed labels: {report['reviewed']}."
        ),
        "Shortest generated output per edit family and finding (not a global minimum):",
        "",
    ]
    seen = set()
    for row in sorted(report["results"], key=lambda r: r["bytes"]):
        key = (row["verdict"], row["family"])
        if row["verdict"] == "agree" or key in seen:
            continue
        seen.add(key)
        lines.append(
            f"- {row['id']} {row['verdict']}: {row['family']} at {encode(row['path'])} "
            f"({row['left']} → {row['right']}, expected {row['want']})"
        )
        if "output" in row:
            lines.append("  " + encode([row["expected"], row["output"]]))
    lines += ["", "Strict JSON with any reviewed labels. CLEAR is not proof for untested inputs."]
    return "\n".join(lines)


def render(report):
    template = files("emkit").joinpath("parity.html").read_text(encoding="utf8")
    return template.replace("__RESULTS__", encode(report).replace("<", r"\u003c"))


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, epilog="Start here: evalmutant-parity demo --show --html parity.html"
    )
    parser.add_argument(
        "action",
        choices=["demo", "prepare", "compare", "grade", "review"],
        help="demo: recorded replay; prepare: raw inputs; compare: check decisions; grade: emit votes; review: blank label file",
    )
    parser.add_argument("--review", type=Path, help="validated suite-specific JSON label overrides")
    parser.add_argument(
        "--cases", type=Path, help="approved JSON fixture array instead of three synthetic cases"
    )
    parser.add_argument(
        "--left", default="native", help="baseline grader or grades file (default: native)"
    )
    parser.add_argument("--right", help="strict, native, recorded, or a grade file")
    parser.add_argument(
        "--show",
        action="store_true",
        help="include response values and review reasons; use only with approved data",
    )
    parser.add_argument(
        "--json", action="store_true", help="write a machine-readable report to stdout"
    )
    parser.add_argument(
        "--gate",
        action="store_true",
        help="exit 1 for BLOCK, 3 for REVIEW, 0 for CLEAR; invalid input exits 2",
    )
    parser.add_argument("--html", type=Path, help="create a new standalone reviewer report")
    parser.add_argument(
        "--ci",
        action="store_true",
        help="enforce the gate with aggregate-only JSON; no case or grader names",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)
    if args.ci:
        if args.action not in ("demo", "compare") or args.html or args.show:
            parser.error("--ci requires demo or compare without --html or --show")
        args.gate = True
    if args.action == "compare" and not args.right:
        parser.error("compare requires --right GRADER_OR_FILE")
    if args.action not in ("demo", "compare") and (
        args.review or args.gate or args.right or args.html
    ):
        parser.error("--review, --gate, --html and --right require demo or compare")

    def read(path):
        return decode(Path(path).read_text(encoding="utf8"))

    try:
        suite = plan(read(args.cases) if args.cases else EXAMPLES)
        if args.action == "review":
            print(encode(review_file(suite)))
            return 0

        def resolve(name):
            if name == "recorded":
                return decode(files("emkit").joinpath("promptfoo.json").read_text(encoding="utf8"))
            if name in ("native", "strict"):
                return grade(suite, native if name == "native" else accepts, name)
            return read(name)

        if args.action == "prepare":
            print(encode(export(suite)))
            return 0
        if args.action == "grade":
            if args.left not in ("native", "strict"):
                parser.error("grade accepts --left native or strict")
            print(encode(resolve(args.left)))
            return 0
        review = read(args.review) if args.review else None
        if args.review and review is None:
            parser.error("review file must be a JSON object, not null")
        report = compare(
            suite,
            resolve(args.left),
            resolve(args.right or "recorded"),
            args.show,
            review,
        )
        if args.html:
            with args.html.open("x", encoding="utf8") as handle:
                handle.write(render(report))
        if args.ci:
            totals = {
                k: report[k]
                for k in ("policy", "status", "planned", "reviewed", "candidate_misses", "counts")
            }
            print(
                encode(
                    {"schema": "evalmutant.ci/1", "engine": __version__, "kind": "parity", **totals}
                )
            )
        else:
            print(encode(report) if args.json else summary(report))
        return {"CLEAR": 0, "BLOCK": 1, "REVIEW": 3}[report["status"]] if args.gate else 0
    except (OSError, ValueError, RecursionError, OverflowError) as exc:
        if args.ci:
            parser.error("invalid input; inspect privately without --ci")
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
