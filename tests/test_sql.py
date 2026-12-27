import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from evalmutant_sql import compare, demo
from evalmutant_sql.__main__ import main


class SQLTests(unittest.TestCase):
    def setUp(self):
        self.spec = demo()
        self.sql = self.spec["candidate"]

    def test_witness(self):
        report = compare(self.spec, self.sql)
        self.assertEqual(len(report["worlds"]), 46)
        self.assertTrue(report["worlds"][0]["match"])
        self.assertEqual(report["differences"], 9)
        w = report["witness"]
        self.assertEqual((w["before"], w["after"]), (5, 3))
        self.assertEqual((w["expected"], w["actual"]), ([[4400]], [[8800]]))
        self.assertEqual(compare(w["replay"], self.sql)["differences"], 1)

    def test_pair_only(self):
        sql = self.spec["reference"].replace("SUM(", "SUM(DISTINCT ")
        self.assertIsNone(compare(self.spec, sql, depth=1)["witness"])
        self.assertEqual(compare(self.spec, sql)["differences"], 1)

    def test_reference(self):
        self.assertEqual(compare(self.spec, self.spec["reference"])["differences"], 0)

    def test_multiplicity(self):
        self.spec["reference"] = "SELECT 1"
        self.assertEqual(compare(self.spec, "SELECT 1 UNION ALL SELECT 1")["witness"]["after"], 0)

    def test_empty_shape(self):
        self.spec["reference"] = "SELECT 1 WHERE 0=1"
        self.assertIsNotNone(compare(self.spec, "SELECT 1,2 WHERE 0=1")["witness"])

    def test_order(self):
        self.spec["reference"] = "SELECT 1 UNION ALL SELECT 2"
        sql = "SELECT 2 UNION ALL SELECT 1"
        self.assertIsNone(compare(self.spec, sql)["witness"])
        self.spec["ordered"] = True
        self.assertIsNotNone(compare(self.spec, sql)["witness"])

    def test_invalid_inputs(self):
        for kw in [{"schema": []}, {"changes": {"empty": {}}}, {"ordered": "false"}]:
            with self.assertRaises(ValueError):
                compare(dict(self.spec, **kw), self.sql)

    def test_cli(self):
        with (
            tempfile.TemporaryDirectory() as d,
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            path = Path(d) / "replay.json"
            self.assertEqual(main(["demo", "--save", str(path)]), 1)
            self.assertEqual(main([str(path), "--json"]), 1)
            self.assertEqual(main(["demo", "--save", str(path)]), 2)
            spec = json.loads(path.read_text())
            spec["candidate"] = spec["reference"]
            path.write_text(json.dumps(spec))
            self.assertEqual(main([str(path)]), 0)
            spec["candidate"] = "SELECT unknown_column FROM orders"
            path.write_text(json.dumps(spec))
            self.assertEqual(main([str(path)]), 2)
