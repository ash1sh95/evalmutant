import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from emkit import parity as p

ROOT = Path(__file__).resolve().parents[1]


class ParityTests(unittest.TestCase):
    def test_cli_rejects_null_review(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "policy.json"
            path.write_text("null", encoding="utf8")
            with self.assertRaises(SystemExit) as err, contextlib.redirect_stderr(io.StringIO()):
                p.main(["compare", "--right", "strict", "--review", str(path), "--gate"])
            self.assertEqual(err.exception.code, 2)

    def test_gate_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "existing.html"
            path.write_text("original", encoding="utf8")
            with self.assertRaises(SystemExit) as err, contextlib.redirect_stderr(io.StringIO()):
                p.main(["demo", "--html", str(path)])
            self.assertEqual(err.exception.code, 2)
            self.assertEqual(path.read_text(encoding="utf8"), "original")

    def test_partial_grade_gate(self):
        with tempfile.TemporaryDirectory() as folder:
            record = Path(folder) / "partial.json"
            self.new["rows"].pop()
            record.write_text(p.encode(self.new), encoding="utf8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(p.main(["compare", "--right", str(record), "--json", "--gate"]), 3)
            self.assertEqual(json.loads(out.getvalue())["policy"], "strict-json/1")

    def test_inert_report(self):
        self.old["grader"] = "</script><h1>test</h1>"
        report = p.compare(self.s, self.old, self.new)
        self.assertNotIn("</script><h1>", p.render(report))
        self.assertNotIn("9007199254740992", p.render(report))

    def setUp(self):
        self.s = p.plan(p.EXAMPLES)
        self.old = p.grade(self.s, p.native, "native")
        self.new = p.grade(self.s, p.accepts, "exact")

    def test_observations(self):
        pf = p.decode((ROOT / "emkit/promptfoo.json").read_text())
        r = p.compare(self.s, self.old, pf)
        self.assertEqual(
            r["counts"],
            {"agree": 51, "regression": 1, "recovery": 4, "shared_miss": 18, "unresolved": 0},
        )
        self.assertEqual(r["candidate_misses"], 19)
        self.assertTrue(
            all(x["left"] and x["right"] for x in r["results"] if x["family"] == "control")
        )
        self.assertNotIn("9007199254740992", p.encode(r))

    def test_representation(self):
        root = ROOT / "examples/parity"
        suite = p.plan(p.decode((root / "ids.json").read_text()))
        result = p.compare(
            suite,
            p.grade(suite, p.native, "python"),
            p.decode((root / "id-grades.json").read_text()),
        )
        lookup = {r["family"]: r for r in result["results"]}
        self.assertEqual(lookup["increment"]["verdict"], "regression")
        self.assertEqual(lookup["next-id"]["verdict"], "agree")
        self.assertFalse(lookup["next-id"]["right"])

    def test_control_variants(self):
        expected = {"a": True, "b": 2}
        self.assertTrue(p.accepts(expected, ' {"b":2, "a":true} '))
        for raw in ['{"a":1,"b":2}', '{"a":true,"b":2.0}', '{"a":true,"a":true,"b":2}', "{}", "{"]:
            self.assertFalse(p.accepts(expected, raw))

    def test_determinism(self):
        self.assertEqual(p.export(p.plan(p.EXAMPLES)), p.export(self.s))
        self.assertEqual(len(self.s["probes"]), len({x["id"] for x in self.s["probes"]}))

    def test_nested_pointer(self):
        s = p.plan([{"id": "one", "expected": {"a/b~": [{"0": True}]}}])
        r = next(x for x in s["probes"] if x["family"] == "flip")
        self.assertEqual(r["path"], "/a~1b~0/0/0")
        self.assertEqual(p.decode(r["output"]), {"a/b~": [{"0": False}]})

    def test_bad_fixtures(self):
        for cases in [[], [{}], p.EXAMPLES * 2, [{"id": "test", "expected": 1}]]:
            with self.assertRaises(ValueError):
                p.plan(cases)
        for raw in ['{"a":1,"a":2}', "NaN", "1e999"]:
            with self.assertRaises(ValueError):
                p.decode(raw)

    def test_missing_unstable_and_error(self):
        self.new["rows"].pop()
        self.new["rows"][0]["votes"] = [True, False]
        self.new["rows"][1]["votes"] = [None, True]
        result = p.compare(self.s, self.old, self.new)
        self.assertEqual(result["status"], "REVIEW")
        self.assertEqual(result["counts"]["unresolved"], 3)
        self.assertEqual(result["planned"], sum(result["counts"].values()))

    def test_block_even_if_left_missing(self):
        self.old["rows"] = []
        self.new["rows"][0]["votes"] = [False, False]
        self.assertEqual(p.compare(self.s, self.old, self.new)["status"], "BLOCK")

    def test_shared_blind_spot(self):
        r = p.compare(self.s, self.old, self.old)
        self.assertEqual(r["status"], "BLOCK")
        self.assertEqual(r["counts"]["shared_miss"], 22)

    def test_corrupt_result(self):
        for change in [
            {"suite": "bad"},
            {"rows": self.old["rows"] * 2},
            {"rows": [{"id": "unknown", "votes": [True, True]}]},
            {"rows": [{"id": "p0000", "votes": [1, 1]}]},
        ]:
            with self.assertRaises(ValueError):
                p.compare(self.s, self.old, {**self.new, **change})

    def test_reviewed_contract(self):
        review = p.review_file(self.s)
        review["overrides"] = [{"id": "p0008", "accept": True, "reason": "Decimal permitted"}]
        r = p.compare(self.s, self.old, self.new, review=review)
        self.assertEqual(r["counts"]["regression"], 1)
        self.assertNotIn("Decimal permitted", p.encode(r))
        review["overrides"] *= 2
        with self.assertRaises(ValueError):
            p.compare(self.s, self.old, self.new, review=review)

    def test_stale_review(self):
        review = p.review_file(p.plan(p.EXAMPLES[::-1]))
        with self.assertRaises(ValueError):
            p.compare(self.s, self.old, self.new, review=review)

    def test_invalid_scorer(self):
        for fn in [lambda *_: 1, lambda *_: 1 / 0]:
            result = p.compare(self.s, self.old, p.grade(self.s, fn, "error"))
            self.assertEqual(result["counts"]["unresolved"], 74)

    def test_gate(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(p.main(["demo", "--json", "--gate"]), 1)
            self.assertEqual(json.loads(out.getvalue())["planned"], 74)
            self.assertEqual(p.main(["compare", "--right", "strict", "--gate"]), 0)

    def test_no_implicit_candidate(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            p.main(["compare", "--gate"])
