import contextlib
import io
import json
import unittest

from evalmutant import audit, main, mutations


def fixture():
    return {
        "id": "sample",
        "output": {"text": "Cost $1,424.95", "tools": ["cost"]},
        "operators": ["number", "drop_tool", "repeat_tool"],
    }


def accepted(expected, actual):
    return True


class MutationTests(unittest.TestCase):
    def test_precise_decimal(self):
        values = list(mutations({"text": "Cost $1,424.95; -2.00"}, ["number"]))
        self.assertEqual(
            [v["text"] for _, v in values], ["Cost $1,425.95; -2.00", "Cost $1,424.95; -1.00"]
        )

    def test_very_large_number(self):
        value = "9" * 50
        self.assertEqual(next(mutations({"text": value}, ["number"]))[1]["text"], "1" + "0" * 50)

    def test_ids_are_not_numbers(self):
        self.assertEqual(list(mutations({"text": "abc123 sku3a"}, ["number"])), [])

    def test_swap(self):
        self.assertEqual(
            next(mutations({"tools": ["a", "b"]}, ["swap_tools"]))[1]["tools"], ["b", "a"]
        )

    def test_drop_field(self):
        self.assertEqual(
            next(mutations({"tools": [], "cost": 1}, ["drop_field"]))[1], {"tools": []}
        )

    def test_noop(self):
        with self.assertRaisesRegex(ValueError, "no applicable"):
            audit([dict(fixture(), operators=["swap_tools"])], accepted)

    def test_injected_tool(self):
        self.assertEqual(
            next(mutations({"tools": []}, ["extra_tool"], "read"))[1]["tools"], ["read"]
        )

    def test_unique_outputs(self):
        case = dict(fixture(), output={"tools": ["x", "x"]}, operators=["drop_tool", "repeat_tool"])
        self.assertEqual(audit([case], accepted)["survived"], 2)

    def test_missing_extra(self):
        with self.assertRaisesRegex(ValueError, "explicit"):
            audit([dict(fixture(), operators=["extra_tool"])], accepted)

    def test_malformed(self):
        for invalid in (
            [],
            [{}],
            [fixture(), fixture()],
            [dict(fixture(), output={"tools": "x"})],
            [dict(fixture(), operators=["typo"])],
            [dict(fixture(), operators=[])],
            [None],
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                audit(invalid, accepted)

    def test_reject_baseline(self):
        with self.assertRaisesRegex(ValueError, "baseline rejected"):
            audit([fixture()], lambda *_: False)

    def test_type(self):
        with self.assertRaisesRegex(ValueError, "bool"):
            audit([fixture()], lambda *_: 1)

    def test_inconsistent(self):
        decisions = iter([True, False])
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            audit([fixture()], lambda *_: next(decisions))

    def test_crash_not_caught(self):
        with self.assertRaisesRegex(ValueError, "IndexError"):
            audit([fixture()], lambda _, out: out["tools"][0] == "cost")

    def test_isolation(self):
        def mutate(expected, actual):
            actual["tools"].append("oops")
            expected["x"] = True
            return True

        case = fixture()
        report = audit([case], mutate, include_outputs=True)
        self.assertNotIn("oops", json.dumps(report))
        self.assertEqual(case, fixture())

    def test_report(self):
        report = audit([fixture()], lambda _, out: "cost" in out["tools"])
        self.assertEqual((report["caught"], report["survived"]), (1, 2))
        self.assertNotIn("1,424", json.dumps(report))

    def test_cli_budget(self):
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(main(["demo", "--json", "--max-survivors", "1"]), 1)
        self.assertEqual(json.loads(buf.getvalue())["survived"], 2)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["demo", "--max-survivors", "2"]), 0)

    def test_cli_error(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["demo", "--max-survivors", "-1"]), 2)
