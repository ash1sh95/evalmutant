"""Optional local MCP tools. No path, import, shell, tracking or execution tools."""

import json
from typing import Any, Literal

from emkit import exact, refund, route
from evalmutant import audit


def probe(cases: list[dict], scorer: Literal["route", "exact"] = "route") -> dict[str, Any]:
    """Use only synthetic JSON and a built-in scorer. No plugins or file access."""
    if not 1 <= len(cases) <= 10 or len(json.dumps(cases, allow_nan=False)) > 12000:
        raise ValueError("use 1–10 small fixtures (at most 12000 serialized characters)")
    if scorer not in ("route", "exact"):
        raise ValueError("unknown scorer")
    return audit(cases, route if scorer == "route" else exact)


def main():
    from mcp.server.fastmcp import FastMCP

    server = FastMCP("EvalMutant")
    server.tool()(probe)

    @server.tool()
    def refund_comparison() -> dict[str, Any]:
        """Compare two deterministic scorers on a synthetic refund. No tool is executed."""
        return {name: probe(refund(), name) for name in ("route", "exact")}

    server.run(transport="stdio")


if __name__ == "__main__":
    main()
