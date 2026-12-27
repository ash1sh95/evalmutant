"""EvalMutant's offline structured trace format and reference scorers."""

import json
import math
from copy import deepcopy
from importlib.resources import files

__version__ = "1.2.0rc1"

STRUCTURED = ("change_arg", "drop_arg", "change_field", "drop_citation", "change_citation")


def decode(raw):
    """Reject ambiguous or non-finite JSON in input records."""

    def unique(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise ValueError("duplicate object member")
            out[key] = value
        return out

    value = json.loads(raw, object_pairs_hook=unique)
    json.dumps(value, allow_nan=False)
    return value


def refund():
    return json.loads(files("emkit").joinpath("refund.json").read_text(encoding="utf8"))


def names(output):
    return (
        [item["name"] for item in output.get("calls", [])]
        if "calls" in output
        else output.get("tools", [])
    )


def route(expected, actual):
    """Deliberately incomplete: compare only ordered names."""
    return bool("calls" in expected or "tools" in expected) and names(expected) == names(actual)


def exact(expected, actual):
    """Fixed-format JSON only. Distinguish true, 1, and 1.0."""
    return json.dumps(expected, sort_keys=True, allow_nan=False) == json.dumps(
        actual, sort_keys=True, allow_nan=False
    )


def _leaves(value, path=()):
    if isinstance(value, dict):
        for key in sorted(value):
            yield from _leaves(value[key], (*path, key))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _leaves(child, (*path, index))
    else:
        yield path, value


def _edit(value):
    if isinstance(value, bool):
        return not value
    if value is None:
        return "missing"
    if isinstance(value, str):
        return value + "_edited"
    if isinstance(value, int):
        return value + 1
    if isinstance(value, float) and math.isfinite(value):
        return value + 1 if value + 1 != value else -value
    raise ValueError("expected finite JSON scalar")


def validate(output, operators):
    if "calls" in output:
        calls = output["calls"]
        if (
            "tools" in output
            or not isinstance(calls, list)
            or not all(
                isinstance(call, dict)
                and isinstance(call.get("name"), str)
                and call["name"].strip()
                and isinstance(call.get("arguments"), dict)
                for call in calls
            )
        ):
            raise ValueError("use either tools or calls with name and arguments object")
    if any(op in operators for op in ("change_arg", "drop_arg")) and "calls" not in output:
        raise ValueError("argument operators require calls")
    if any(op in operators for op in ("change_citation", "drop_citation")) and (
        not isinstance(output.get("citations"), list)
        or not all(isinstance(c, str) and c.strip() for c in output["citations"])
    ):
        raise ValueError("provide a list of citation identifiers")
    if "change_field" in operators and not isinstance(output.get("fields"), dict):
        raise ValueError("change_field requires a fields object")


def structured(output, operators):
    for op, root in (("change_arg", "calls"), ("drop_arg", "calls"), ("change_field", "fields")):
        if op not in operators:
            continue
        for path, value in _leaves(output[root]):
            if root == "calls" and path[1] != "arguments":
                continue
            changed = deepcopy(output)
            parent = changed[root]
            for key in path[:-1]:
                parent = parent[key]
            if op == "drop_arg":
                del parent[path[-1]]
            else:
                parent[path[-1]] = _edit(value)
            pointer = "/".join(str(k).replace("~", "~0").replace("/", "~1") for k in path)
            yield f"{op}:/{root}/{pointer}", changed
    for op in ("drop_citation", "change_citation"):
        if op in operators:
            for i in range(len(output["citations"])):
                changed = deepcopy(output)
                if op == "drop_citation":
                    del changed["citations"][i]
                else:
                    changed["citations"][i] += "_edited"
                yield f"{op}:{i}", changed
