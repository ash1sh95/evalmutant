"""Reproduce the curated contrast set using a locally installed wheel."""

import json
import sys
from pathlib import Path

from evalmutant_sql import compare, demo


def main(engine):
    candidates = json.loads(Path(__file__).with_name("candidates.json").read_text())
    print("| Query | Base | Single failures / 9 | Pair failures / 36 |")
    print("|:--|:--|--:|--:|")
    for name, sql in candidates.items():
        result = compare(demo(), sql, engine=engine)
        worlds = result["worlds"]
        assert len(worlds) == 46 and worlds[0]["match"], name
        assert (result["differences"] == 0) == name.startswith("control:"), name
        singles, pairs = (
            sum(not w["match"] for w in worlds if len(w["changes"]) == n) for n in (1, 2)
        )
        print(f"| {name} | Match | {singles} | {pairs} |")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "sqlite")
