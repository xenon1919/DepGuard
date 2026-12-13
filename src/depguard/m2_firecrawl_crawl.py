"""
M2: add a second MCP server (Firecrawl) and chain it onto M1.

Exa gave us search results with URLs. Firecrawl turns one of those URLs
into clean Markdown we could actually feed to an LLM. This script still
does everything by hand -- no agent, no LangGraph -- so we can see exactly
how two MCP servers compose: the output of one becomes the input to the
next.
"""

import asyncio
import json
import os

from dotenv import load_dotenv

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

load_dotenv()

FIRECRAWL_API_KEY = os.getenv("FIRECRAWL_API_KEY")

# Firecrawl's remote MCP server takes the API key as part of the URL path,
# not a query param like Exa did.
FIRECRAWL_MCP_URL = f"https://mcp.firecrawl.dev/{FIRECRAWL_API_KEY}/v2/mcp"

# A real Stripe changelog URL, hardcoded for now -- in M4 this will come
# from the Exa search step instead of being typed in.
TEST_URL = "https://docs.stripe.com/changelog"


async def main() -> None:
    async with streamable_http_client(FIRECRAWL_MCP_URL) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            print("=== Tools Firecrawl's MCP server exposes ===")
            for tool in tools.tools:
                print(f"- {tool.name}: {tool.description[:120]}")

            print(f"\n=== Scraping {TEST_URL} ===")
            result = await session.call_tool(
                "firecrawl_scrape",
                {"url": TEST_URL, "formats": ["markdown"]},
            )
            for block in result.content:
                if hasattr(block, "text"):
                    # firecrawl_scrape wraps its result as a JSON string;
                    # the actual page content lives under the "markdown" key.
                    payload = json.loads(block.text)
                    markdown = payload["markdown"]
                    print(markdown.encode("ascii", "replace").decode("ascii")[:2000])


if __name__ == "__main__":
    asyncio.run(main())
