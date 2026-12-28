import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from emkit.metric import _demo_metric, changes
from evalmutant import check, main

ROWS = [{"question": "q", "answer": "$12.50"}]


def strict(example, pred, trace=None):
    return example.answer == pred.answer


class Metric(unittest.TestCase):
    def test_finds_punctuation_blind_spot(self):
        report = check(_demo_metric, ROWS, "answer")
        self.assertEqual([r["after"] for r in report.missed], ["$1250"])
        self.assertFalse(report.ok)
        self.assertIn("'$12.50' -> '$1250'", str(report))
        self.assertTrue(check(strict, ROWS, "answer").ok)

    def test_text_changes(self):
        self.assertIn(("lose_minus", "4.2%"), list(changes("-4.2%")))
        self.assertIn(("add_one", "1,001.00"), list(changes("1,000.00")))
        self.assertIn(("flip_answer", "no"), list(changes("Yes")))
        self.assertIn(("add_not", "It is not open"), list(changes("It is open")))
        self.assertFalse([c for c in changes("It is not open") if c[0] == "add_not"])
        self.assertEqual(list(changes("")), [])

    def test_nested_values(self):
        self.assertEqual(list(changes(True)), [("flip_answer", False)])
        self.assertIn(("add_one", {"n": [3]}), list(changes({"n": [2]})))
        self.assertIn(("drop_item", ()), list(changes((2,))))

    def test_numeric_scores_and_threshold(self):
        def partial(example, pred, trace=None):
            return 1.0 if pred.answer == example.answer else 0.6

        self.assertTrue(check(partial, ROWS, "answer").ok)
        self.assertFalse(check(partial, ROWS, "answer", threshold=0.5).caught)

    def test_five_argument_feedback_metric(self):
        def gepa(gold, pred, trace, pred_name, pred_trace):
            return SimpleNamespace(score=float(gold.answer == pred.answer), feedback="")

        self.assertTrue(check(gepa, ROWS, "answer").ok)

    def test_crash_is_not_a_catch(self):
        def brittle(example, pred, trace=None):
            return float(pred.answer.strip("$")) == 12.5

        report = check(brittle, ROWS, "answer")
        self.assertTrue(report.errors)
        self.assertFalse(report.ok)

    def test_invalid_runs(self):
        for metric, rows, outputs in [
            (lambda e, p: False, ROWS, "answer"),
            (lambda e, p: float("nan"), ROWS, "answer"),
            (strict, ROWS, None),
            (strict, ROWS, "missing"),
            (strict, [], "answer"),
        ]:
            with self.assertRaises(ValueError):
                check(metric, rows, outputs)
        with self.assertRaises(TypeError):
            check(strict, ["text"], "answer")

    def test_metric_cannot_alter_the_reference(self):
        def rude(example, pred, trace=None):
            same = example.answer == pred.answer
            example["answer"] = pred["answer"] = "changed"
            return same

        self.assertTrue(check(rude, ROWS, "answer").ok)
        self.assertEqual(ROWS[0]["answer"], "$12.50")

    def test_cli(self):
        def run(*args):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = main(list(args))
            return code, out.getvalue(), err.getvalue()

        self.assertEqual(run()[0], 0)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rows.jsonl"
            path.write_text(json.dumps(ROWS[0]) + "\n")
            spec = "emkit.metric:_demo_metric"
            code, out, _ = run("check", spec, str(path), "--outputs", "answer", "--summary")
            self.assertEqual((code, json.loads(out)["missed"]), (1, 1))
            self.assertNotIn("12.50", out)
            bad = run("check", "no_such_module:x", str(path), "--outputs", "answer")
            self.assertEqual(bad[0], 2)

    def test_dspy_examples(self):
        os.environ.setdefault("DSPY_CACHEDIR", tempfile.gettempdir())
        try:
            import dspy
            from dspy.evaluate import answer_exact_match
        except ImportError:
            self.skipTest("dspy not installed")
        example = dspy.Example(**ROWS[0])
        with self.assertRaises(ValueError):
            check(answer_exact_match, [example])
        report = check(answer_exact_match, [example.with_inputs("question")])
        self.assertEqual([r["after"] for r in report.missed], ["$1250"])


if __name__ == "__main__":
    unittest.main()
