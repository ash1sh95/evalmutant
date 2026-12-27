import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path

from evalmutant import main, regressions


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.buffer = io.StringIO()
        with contextlib.redirect_stdout(self.buffer):
            self.assertEqual(main(["demo", "--json"]), 0)
        self.report = json.loads(self.buffer.getvalue())
        self.old = copy.deepcopy(self.report)

    def test_equal_total_can_hide_regression(self):
        first, second = self.old["results"][:2]
        first["status"], second["status"] = second["status"], first["status"]
        self.assertEqual(
            regressions(self.old, self.report), [{"case": "invoice", "mutation": "number:0"}]
        )

    def test_reordered_rows(self):
        self.old["results"].reverse()
        self.assertEqual(regressions(self.old, self.report), [])

    def test_invalid_comparisons(self):
        for rows in ([], [None], self.old["results"][1:], self.old["results"] * 2):
            with self.assertRaises(ValueError):
                regressions(dict(self.old, results=rows), self.report)

    def test_cli_codes(self):
        with (
            tempfile.TemporaryDirectory() as d,
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            path = Path(d) / "baseline.json"
            args = ["demo", "--baseline", str(path)]
            path.write_text(json.dumps(self.old))
            self.assertEqual(main(args), 0)
            self.old["results"][0]["status"] = "caught"
            path.write_text(json.dumps(self.old))
            self.assertEqual(main(args), 1)
            self.old["fixture_id"] = "different"
            path.write_text(json.dumps(self.old))
            self.assertEqual(main(args), 2)
