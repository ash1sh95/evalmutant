"""Rebuild the entire sample from a clean, pinned local agent kit checkout."""

import json
import subprocess
import sys

from agent_kit import load_dataset, score_case
from examples.workspace_insight_agent import DATA, build_agent

from evalmutant import audit

PIN = "bb4863353dbf2572b3cc76aa5169ac043c3d562a"
UPDATED = "2d92cae66b3f5d1099ccd4c10495ac28f1d5ae15"
ROOT = DATA.parents[1]


def study(updated=False):
    revision = subprocess.check_output(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True
    ).strip()
    target = UPDATED if updated else PIN
    if revision != target:
        raise ValueError("Expected kit revision " + target)
    cases = load_dataset(ROOT / "evals/dataset.jsonl")
    lookup = {case.id: case for case in cases}
    fixtures = []
    for case in cases:
        result = build_agent().run(case.question)
        fixtures.append(
            {
                "id": case.id,
                "expected": {"id": case.id},
                "output": {"text": result.answer, "tools": result.tools_used},
                "operators": ["number", "drop_tool", "repeat_tool", "extra_tool"],
                "extra_tool": "search_docs"
                if "search_docs" not in result.tools_used
                else "query_billing",
            }
        )

    def original(expected, actual):
        return score_case(lookup[expected["id"]], actual["text"], actual["tools"]).passed

    def exact_route(expected, actual):
        tool = lookup[expected["id"]].expected_tool
        return original(expected, actual) and actual["tools"] == ([tool] if tool else [])

    if updated:
        return {"revision": revision, "contracts": audit(fixtures, original)}
    return {
        "revision": revision,
        "original": audit(fixtures, original),
        "exact_route": audit(fixtures, exact_route),
    }


if __name__ == "__main__":
    print(json.dumps(study(updated="--updated" in sys.argv), indent=2))
