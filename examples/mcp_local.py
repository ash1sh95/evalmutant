"""Exercise the installed MCP server over an actual stdio connection."""

import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from emkit import refund


async def check():
    params = StdioServerParameters(command=sys.executable, args=["-I", "-m", "emkit.server"])
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        assert {t.name for t in (await session.list_tools()).tools} == {
            "probe",
            "refund_comparison",
        }
        data = await session.call_tool("refund_comparison", {})
        assert not data.isError and data.structuredContent["route"]["caught"] == 2
        result = await session.call_tool("probe", {"cases": refund(), "scorer": "exact"})
        assert not result.isError and result.structuredContent["caught"] == 9
        print("MCP: refund_comparison and probe passed")


if __name__ == "__main__":
    asyncio.run(check())
