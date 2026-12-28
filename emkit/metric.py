"""Test a metric before trusting it: break known-good answers and see if the score drops.

Works with any ``metric(example, prediction, trace=None)`` callable, including DSPy metrics.
DSPy is never imported unless the examples are DSPy objects.
"""

import argparse
import copy
import importlib
import inspect
import json
import math
import re
import sys
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from emkit import decode

NUMBER = re.compile(r"(?<![\w.,+-])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?!\w|[.,]\d)")
VERB = re.compile(
    r"\b(is|are|was|were|can|will|should|does|did|has|must)\b(?! not\b)", re.IGNORECASE
)
OPPOSITE = {"yes": "no", "no": "yes", "true": "false", "false": "true"}


class Record(dict):
    """A dictionary with attribute access, matching how metrics read examples."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name) from None


@dataclass
class Report:
    results: list = field(default_factory=list)

    def _with(self, status):
        return [r for r in self.results if r["status"] == status]

    @property
    def missed(self):
        return self._with("missed")

    @property
    def caught(self):
        return self._with("caught")

    @property
    def errors(self):
        return self._with("error")

    @property
    def ok(self):
        """True only when every wrong answer was scored and scored lower."""
        return bool(self.results) and len(self.caught) == len(self.results)

    def summary(self):
        kinds = {}
        for row in self.results:
            seen = kinds.setdefault(row["change"], {"caught": 0, "missed": 0, "error": 0})
            seen[row["status"]] += 1
        return {
            "verdict": "PASS" if self.ok else "BLOCK",
            "probes": len(self.results),
            "caught": len(self.caught),
            "missed": len(self.missed),
            "errors": len(self.errors),
            "changes": kinds,
        }

    def __str__(self):
        lines = [f"Your metric caught {len(self.caught)} of {len(self.results)} wrong answers."]
        for title, rows in (("Accepted as correct", self.missed), ("Metric crashed", self.errors)):
            if rows:
                lines += ["", title + ":"]
                lines += [
                    f"  {r['change']:<14} {r['field']}: {r['before']!r} -> {r['after']!r}"
                    for r in rows
                ]
        if self.missed:
            lines += ["", "Decide which of these matter, then tighten the metric and rerun."]
        return "\n".join(lines)


def _text(value):
    if value.strip().lower() in OPPOSITE:
        yield "flip_answer", OPPOSITE[value.strip().lower()]
    for match in NUMBER.finditer(value):
        before, after = value[: match.start()], value[match.end() :]
        number = match[0]
        amount = Decimal(number.replace(",", "")) + 1
        places = len(number.partition(".")[2])
        grouping = "," if "," in number else ""
        yield "add_one", f"{before}{amount:{grouping}.{places}f}{after}"
        if places and Decimal(number.replace(",", "")):
            yield "lose_decimal", before + number.replace(".", "") + after
        if number.startswith("-") and Decimal(number.replace(",", "")):
            yield "lose_minus", before + number[1:] + after
    if verb := VERB.search(value):
        yield "add_not", f"{value[: verb.end()]} not{value[verb.end() :]}"
    if value.strip():
        yield "retract", f"{value} Actually, that is wrong."
        yield "empty", ""


def changes(value):
    """Yield (change, wrong value). Each differs from the original by one mistake."""
    if isinstance(value, str):
        yield from _text(value)
    elif isinstance(value, bool):
        yield "flip_answer", not value
    elif isinstance(value, (int, float)):
        if math.isfinite(value) and value + 1 != value:
            yield "add_one", value + 1
    elif isinstance(value, (list, tuple)):
        for i, item in enumerate(value):
            yield "drop_item", value[:i] + value[i + 1 :]
            for change, wrong in changes(item):
                yield change, value[:i] + type(value)([wrong]) + value[i + 1 :]
    elif isinstance(value, dict):
        for key, item in value.items():
            yield "drop_key", {k: v for k, v in value.items() if k != key}
            for change, wrong in changes(item):
                yield change, {**value, key: wrong}


def _extra_args(metric):
    """GEPA-style metrics take five arguments. Pass None for required ones past two."""
    try:
        parameters = inspect.signature(metric).parameters.values()
    except (TypeError, ValueError):
        return 0
    positional = [p for p in parameters if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
    return max(0, sum(p.default is p.empty for p in positional) - 2)


def _score(metric, extra, example, prediction):
    result = metric(copy.deepcopy(example), prediction, *[None] * extra)
    # float() handles bool, numbers and numeric types; feedback objects carry .score.
    score = float(result.score if hasattr(result, "score") else result)
    if not math.isfinite(score):
        raise ValueError("metric returned a non-finite score")
    return score


def _split(example, outputs):
    """Return (example, known-good outputs, prediction factory)."""
    if hasattr(example, "labels") and hasattr(example, "inputs"):
        import dspy

        fields = dict(example.items())
        if outputs is None:
            try:
                outputs = list(example.labels().keys())
            except ValueError as exc:
                raise ValueError(
                    "call .with_inputs(...) on examples or pass outputs=[...]"
                ) from exc
        make = lambda good: dspy.Prediction(**good)
    elif isinstance(example, dict):
        if not outputs:
            raise ValueError("pass outputs=['answer'] to name the known-good answer fields")
        fields, make = example, Record
        example = Record(example)
    else:
        raise TypeError("examples must be dictionaries or dspy.Example objects")
    missing = [name for name in outputs if name not in fields]
    if missing or not outputs:
        raise ValueError(f"output fields not found: {missing or 'none named'}")
    return example, {name: fields[name] for name in outputs}, make


def check(metric, examples, outputs=None, *, threshold=None):
    """Break each known-good answer in small ways and report which ones the metric accepts.

    A wrong answer is caught when it scores below the known-good answer. With ``threshold``,
    it is caught only when it scores below that passing mark. The metric runs once per probe,
    so a model-based judge costs one call per probe.
    """
    if isinstance(outputs, str):
        outputs = [outputs]
    report, extra = Report(), _extra_args(metric)
    for index, raw in enumerate(examples):
        example, good, make = _split(raw, outputs)
        baseline = _score(metric, extra, example, make(copy.deepcopy(good)))
        if baseline <= 0 or (threshold is not None and baseline < threshold):
            raise ValueError(f"example {index}: metric rejects its own known-good answer")
        limit = baseline if threshold is None else threshold
        seen = [good]
        for name, value in good.items():
            for change, wrong in changes(value):
                output = {**good, name: wrong}
                if any(repr(output) == repr(old) for old in seen):
                    continue
                seen.append(output)
                row = {"example": index, "field": name, "change": change}
                row.update(before=value, after=wrong)
                try:
                    score = _score(metric, extra, example, make(copy.deepcopy(output)))
                except Exception as exc:
                    row.update(status="error", error=type(exc).__name__)
                else:
                    row.update(status="caught" if score < limit else "missed", score=score)
                report.results.append(row)
    if not report.results:
        raise ValueError("no answers could be changed; check examples and outputs")
    return report


def _demo_metric(example, prediction, trace=None):
    """Common question-answering normalization: ignore case and punctuation."""

    def clean(text):
        return re.sub(r"[^\w\s]", "", text).lower().split()

    return clean(example.answer) == clean(prediction.answer)


DEMO = [
    {"question": "How much was refunded?", "answer": "$12.50"},
    {"question": "How did revenue change?", "answer": "-4.2%"},
    {"question": "Is the order eligible?", "answer": "yes"},
]


def _load_examples(path):
    text = Path(path).read_text(encoding="utf-8")
    if str(path).endswith(".jsonl"):
        return [decode(line) for line in text.splitlines() if line.strip()]
    rows = decode(text)
    if not isinstance(rows, list):
        raise ValueError("examples must be a JSON array or a .jsonl file")
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="evalmutant check",
        description="Break known-good answers and see whether your metric notices.",
    )
    parser.add_argument("metric", nargs="?", help="trusted module:function; omit for the demo")
    parser.add_argument("examples", nargs="?", help="known-good examples, .json or .jsonl")
    parser.add_argument("--outputs", help="comma-separated answer fields, such as answer")
    parser.add_argument("--threshold", type=float, help="passing score, if your metric has one")
    parser.add_argument("--summary", action="store_true", help="counts-only JSON, safe for CI logs")
    args = parser.parse_args(argv)
    try:
        if args.metric is None:
            print("Demo: a metric that ignores punctuation, like many exact-match metrics.\n")
            metric, rows, outputs = _demo_metric, DEMO, ["answer"]
        else:
            if not args.examples or not args.outputs:
                parser.error("pass an examples file and --outputs, for example --outputs answer")
            module, sep, name = args.metric.partition(":")
            if not sep or not module or not name:
                parser.error("metric format: module:function")
            sys.path.insert(0, str(Path.cwd()))
            metric = getattr(importlib.import_module(module), name)
            rows, outputs = _load_examples(args.examples), args.outputs.split(",")
        report = check(metric, rows, outputs, threshold=args.threshold)
    except Exception as exc:
        detail = type(exc).__name__ if args.summary else f"{type(exc).__name__}: {exc}"
        print(f"evalmutant: could not run: {detail}", file=sys.stderr)
        return 2
    print(json.dumps(report.summary(), sort_keys=True) if args.summary else report)
    if args.metric is None:
        print("\nTry yours: evalmutant check my_module:metric examples.jsonl --outputs answer")
        return 0
    return 0 if report.ok else 1
