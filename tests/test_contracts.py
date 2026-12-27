import json
import unittest
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from evalmutant_contracts import corpus, encode, evaluate, regressions


class Contracts(unittest.TestCase):
    def test_precise_types(self):
        self.assertNotEqual(encode(True), encode(1))
        self.assertEqual(encode(timedelta(microseconds=-1)), ["timedelta_us", -1])
        self.assertEqual(encode(bytearray([0, 255])), encode(bytes([0, 255])))
        self.assertEqual(
            encode(Decimal("123456789012345678901234567890.010")),
            ["decimal", "123456789012345678901234567890.01"],
        )
        self.assertNotEqual(encode(Decimal(1)), encode(1))
        with self.assertRaises(TypeError):
            encode(0.1)

    def test_partial_runs_are_not_passes(self):
        case = next(corpus())
        for cases, values in (([], []), ([case], []), ([case, case], [1, 1])):
            with self.assertRaises(ValueError):
                evaluate(cases, values, lambda c: 1)

    def test_regression_policy(self):
        case = next(corpus())

        def run(n):
            return evaluate([case], [1], lambda c: n)

        self.assertEqual(regressions(run(1), run(2)), [])
        self.assertEqual(regressions(run(2), run(2)), [])
        self.assertEqual(regressions(run(2), run(1)), [case.id])
        self.assertEqual(regressions(run(3), run(2)), [case.id])
        with self.assertRaises(ValueError):
            regressions(run(1), [])
        with self.assertRaises(ValueError):
            regressions(run(1), evaluate([case], [2], lambda c: 2))

    def test_archived_experiment(self):
        base = Path(__file__).resolve().parents[1] / "examples" / "contracts"
        before, after = [
            json.loads((base / f"{name}.json").read_text())["cases"] for name in ("before", "after")
        ]
        self.assertEqual([row["id"] for row in before], [c.id for c in corpus()])
        self.assertEqual(len(before), 110)
        for row in before + after:
            self.assertEqual(row["match"], row["expected"] == row["actual"])
        self.assertEqual(regressions(after, before), [])
        self.assertEqual(len(regressions(before, after)), 27)
        self.assertTrue(all(r["match"] for r in after))
