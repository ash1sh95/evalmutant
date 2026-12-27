import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from emkit import exact, refund, route
from emkit.mlflow import trace_case
from emkit.reports import render, summary
from emkit.server import probe
from emkit.trends import economics, history
from evalmutant import audit, main, mutations


class Structured(unittest.TestCase):
    def test_refund(self):
        self.assertEqual(audit(refund(), route)["caught"], 2)
        self.assertEqual(audit(refund(), exact)["caught"], 9)

    def test_nested_and_pointer(self):
        fields = {"items": [{"a/b~": [10, True, "ok", None, 0.5]}]}
        rows = list(mutations({"fields": fields}, ["change_field"]))
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0][0], "change_field:/fields/items/0/a~1b~0/0")
        self.assertEqual(rows[1][1]["fields"]["items"][0]["a/b~"][1], False)
        self.assertEqual(fields["items"][0]["a/b~"], [10, True, "ok", None, 0.5])

    def test_calls_and_nested_deletion(self):
        first = {"name": "a", "arguments": {"lines": [{"a": 1}]}}
        second = {"name": "b", "arguments": {}}
        out = {"calls": [first, second]}
        rows = dict(mutations(out, ["swap_tools", "drop_arg", "extra_tool"], "x"))
        self.assertEqual(rows["swap_tools:0"]["calls"], [second, first])
        self.assertEqual(rows["extra_tool:0"]["calls"][-1], {"name": "x", "arguments": {}})
        self.assertEqual(
            rows["drop_arg:/calls/0/arguments/lines/0/a"]["calls"][0]["arguments"]["lines"], [{}]
        )
        self.assertEqual(first["arguments"]["lines"][0], {"a": 1})

    def test_wrong_input(self):
        for output, op in [
            ({"calls": [], "tools": []}, "drop_tool"),
            ({"calls": [{}]}, "change_arg"),
            ({"tools": ["a"]}, "drop_arg"),
            ({"citations": [4]}, "change_citation"),
            ({"fields": []}, "change_field"),
        ]:
            with self.assertRaises(ValueError):
                list(mutations(output, [op]))

    def test_dedupe(self):
        base = {"citations": ["a", "a"]}
        self.assertEqual(
            audit(
                [{"id": "a", "expected": base, "output": base, "operators": ["drop_citation"]}],
                exact,
            )["caught"],
            1,
        )

    def test_render_escaping(self):
        cases = refund()
        cases[0]["id"] = "</script><div>hello"
        report = audit(cases, route)
        doc = render(report)
        self.assertNotIn("</script><div>hello", doc)
        self.assertNotIn("ORD-42", doc)
        self.assertNotIn("ORD-42", summary(report))

    def test_reports_and_budget(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            html, md, out = [Path(tmp) / n for n in ["report.html", "report.md", "report.json"]]
            self.assertEqual(
                main(
                    [
                        "refund",
                        "--compare",
                        "exact",
                        "--max-survivors",
                        "0",
                        "--html",
                        str(html),
                        "--markdown",
                        str(md),
                        "--report",
                        str(out),
                    ]
                ),
                1,
            )
            self.assertIn("change_arg", md.read_text())
            self.assertEqual(json.loads(out.read_text())["comparison"]["caught"], 9)
            self.assertNotIn("ORD-42", html.read_text(encoding="utf8"))
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(["refund", "--baseline", str(out), "--report", str(out)]), 2)

    def test_history(self):
        before = dict(audit(refund(), exact), fixture_id="x")
        after = dict(audit(refund(), route), fixture_id="x")
        self.assertEqual(list(history([before, after]))[1]["new_survivors"], 7)
        self.assertEqual(list(history([after, before]))[1]["new_catches"], 7)
        with self.assertRaises(ValueError):
            list(history([after, dict(before, fixture_id="y")]))

    def test_cost(self):
        row = {"variant": "one", "case": "a", "cost_usd": "0.05", "latency_ms": 20, "passed": False}
        self.assertIsNone(economics([row])[0]["usd_per_pass"])
        self.assertEqual(
            economics([row, dict(row, case="b", passed=True)])[0]["usd_per_pass"], "0.10"
        )
        for other in [row, dict(row, case="b", variant="two"), dict(row, case="b", cost_usd="NaN")]:
            with self.assertRaises(ValueError):
                economics([row, other])

    def test_mcp_scope(self):
        self.assertEqual(probe(refund())["caught"], 2)
        with self.assertRaises(ValueError):
            probe(refund(), "custom:scorer")
        with self.assertRaises(ValueError):
            probe(refund() * 11)

    def test_trace(self):
        span = SimpleNamespace(span_type="TOOL", inputs={"x": 1}, name="foo", start_time_ns=1)
        trace = SimpleNamespace(data=SimpleNamespace(spans=[span]))
        with self.assertRaises(ValueError):
            trace_case(trace, "a", allowed_inputs={"foo": []})
        case = trace_case(trace, "a", allowed_inputs={"foo": ["x"]})
        self.assertEqual(audit([case], route)["survived"], 2)
