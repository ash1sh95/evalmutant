import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from emkit import parity
from evalmutant import main


def cli(command, args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = command([*args, "--ci"])
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class PilotTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "private-case.json"
        self.path.write_text(
            '[{"id":"private-label","expected":{"text":"1"},"output":{"text":"1"},"operators":["number"]}]'
        )
        self.args = [str(self.path), "--scorer", "exact", "--max-survivors", "0"]

    def test_no_ambiguous_fixture(self):
        self.path.write_text(self.path.read_text().replace('"output":{', '"output":{"text":"2",'))
        code, out, err = cli(main, self.args)
        self.assertEqual((code, out), (2, ""))
        self.assertNotIn("private-case.json", err)
        self.assertNotIn("private-label", err)

    def test_blanket_pass_not_allowed(self):
        for args in [
            ["refund"],
            ["refund", "--compare", "exact", "--max-survivors", "0"],
            self.args + ["--show"],
            self.args + ["--scorer", "foo:bar"],
        ]:
            self.assertEqual(cli(main, args)[0], 2)

    def test_aggregate_output(self):
        code, out, err = cli(main, self.args)
        self.assertEqual((code, err), (0, ""))
        self.assertNotIn("private", out)
        self.assertEqual(json.loads(out)["caught"], 1)
        self.assertEqual(cli(main, ["refund", "--max-survivors", "0"])[0], 1)

    def test_baseline(self):
        with contextlib.redirect_stdout(io.StringIO()) as capture:
            main(["refund", "--scorer", "exact", "--json"])
        self.path.write_text(capture.getvalue())
        code, out, _ = cli(main, ["refund", "--baseline", str(self.path)])
        self.assertEqual((code, json.loads(out)["regressions"]), (1, 7))
        self.path.write_text('{"results":[],"results":[]}')
        self.assertEqual(cli(main, ["refund", "--baseline", str(self.path)])[0], 2)

    def test_parity_confidential_fields(self):
        inputs = [{"id": "private-label", "expected": {"private-key": 1}}]
        self.path.write_text(json.dumps(inputs))
        suite = parity.plan(inputs)
        grades = parity.grade(suite, parity.accepts, "private-grader")
        file = self.path.with_name("grades.json")
        for count, expected in [(len(grades["rows"]), 0), (1, 3)]:
            file.write_text(json.dumps({**grades, "rows": grades["rows"][:count]}))
            code, out, err = cli(
                parity.main, ["compare", "--cases", str(self.path), "--right", str(file)]
            )
            self.assertEqual(code, expected)
            self.assertNotIn("private", out + err)
            self.assertNotIn("results", json.loads(out))

    def test_gate_and_no_raw_export(self):
        self.assertEqual(cli(parity.main, ["demo"])[0], 1)
        for args in [["prepare"], ["demo", "--show"], ["demo", "--html", str(self.path)]]:
            self.assertEqual(cli(parity.main, args)[0], 2)
        code, out, err = cli(parity.main, ["compare", "--right", "private-missing.json"])
        self.assertEqual((code, out), (2, ""))
        self.assertNotIn("private-missing.json", err)
