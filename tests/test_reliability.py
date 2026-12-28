import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from emkit.reliability import LIMIT, broken, check, main, observe, reference, suite


class Handoff(unittest.TestCase):
    def setUp(self):
        self.doc = observe(reference)

    def test_controls(self):
        self.assertEqual(check(self.doc)["verdict"], "PASS")
        self.assertEqual(len(self.doc["rows"]), 72)
        self.assertNotIn("expected", suite()["inputs"][0])
        self.doc["rows"].reverse()
        self.assertEqual(check(self.doc)["failed_cases"], 0)

    def test_caller_without_grader_failure(self):
        report = check(observe(broken))
        self.assertEqual(report["failed_cases"], 34)
        self.assertEqual(
            report["violations"],
            {"completion": 31, "wrong_handoff": 31, "release": 31, "output": 3},
        )

    def test_unknown_vote_is_not_fail(self):
        self.doc["rows"][0]["gate"] = None
        report = check(self.doc, True)
        self.assertEqual(report["failed_cases"], 1)
        for key in ("missing_state", "wrong_gate", "unstable", "wrong_handoff"):
            self.assertEqual(report["violations"][key], 1)

    def test_privacy_and_output_once_per_case(self):
        for row in self.doc["rows"][:2]:
            row.update(marker_seen=True, output="PRIVATE_TEXT")
        report = check(self.doc, True)
        self.assertNotIn("PRIVATE_TEXT", json.dumps(report))
        self.assertEqual(report["violations"], {"log_marker": 1, "output": 1})

    def test_unavailable_cannot_be_relabelled_as_rejected(self):
        self.doc["rows"][-1].update(gate="FAIL", caller="FAIL", completed=True)
        self.assertEqual(check(self.doc)["failed_cases"], 1)

    def test_missing_and_duplicate(self):
        self.doc["rows"][0] = self.doc["rows"][1]
        with self.assertRaises(ValueError):
            check(self.doc)
        self.doc["rows"].pop()
        with self.assertRaises(ValueError):
            check(self.doc)

    def test_schema(self):
        for extra in [
            {"id": "foreign"},
            {"attempt": True},
            {"gate": "ok"},
            {"released": 1},
            {"completed": None},
            {"marker_seen": None},
            {"output": []},
            {"extra": 1},
        ]:
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                doc = observe(reference)
                doc["rows"][0].update(extra)
                check(doc)
        for header in [{"suite": "stale"}, {"format": "unknown"}, {"attempts": 2.0}]:
            with self.assertRaises(ValueError):
                check(dict(self.doc, **header))

    def test_adapter_error_never_becomes_green(self):
        with self.assertRaises(ValueError):
            observe(lambda *args: {})

    def test_cli(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "PRIVATE_PATH"
            for content, expected in [
                (json.dumps(self.doc).encode(), 0),
                (json.dumps(observe(broken)).encode(), 1),
                (b'{"a":1,"a":2}', 2),
                (b"PRIVATE_TEXT", 2),
                (b"\xff", 2),
                (b"x" * (LIMIT + 1), 2),
            ]:
                path.write_bytes(content)
                with redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(main(["check", str(path)]), expected)
                self.assertNotIn("PRIVATE", output.getvalue())
                self.assertNotIn("findings", json.loads(output.getvalue()))
