"""
M1: the smallest possible MCP client.

Connects to Exa's remote MCP server, lists the tools it exposes (so we can
see what's actually available before calling anything), then runs one real
web search. No LangGraph, no agent loop yet -- just raw MCP calls so we can
see the protocol shape.
"""

import asyncio
import json

from dotenv import load_dotenv
import os

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

load_dotenv()

EXA_API_KEY = os.getenv("EXA_API_KEY")
EXA_MCP_URL = f"https://mcp.exa.ai/mcp?exaApiKey={EXA_API_KEY}"


async def main() -> None:
    async with streamable_http_client(EXA_MCP_URL) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            print("=== Tools Exa's MCP server exposes ===")
            for tool in tools.tools:
                print(f"- {tool.name}: {tool.description}")

            print("\n=== Running a search ===")
            result = await session.call_tool(
                "web_search_exa",
                {"query": "Stripe API changelog 2025 breaking changes", "numResults": 5},
            )
            for block in result.content:
                if hasattr(block, "text"):
                    print(block.text.encode("ascii", "replace").decode("ascii"))


if __name__ == "__main__":
    asyncio.run(main())
