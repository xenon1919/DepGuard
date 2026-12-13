"""
Thin reusable wrappers around the raw MCP calls from M1 and M2.

Each function opens its own short-lived MCP session, calls one tool, and
returns a plain Python value. This is what the PRD calls the "MCP Client
Layer" -- the place that knows each server's connection/auth quirks so the
graph nodes in m4_graph.py don't have to.
"""

import json
import os

from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from depguard.oauth import get_oauth_provider, http_client_for

load_dotenv()

EXA_API_KEY = os.getenv("EXA_API_KEY")
FIRECRAWL_API_KEY = os.getenv("FIRECRAWL_API_KEY")

EXA_MCP_URL = f"https://mcp.exa.ai/mcp?exaApiKey={EXA_API_KEY}"
FIRECRAWL_MCP_URL = f"https://mcp.firecrawl.dev/{FIRECRAWL_API_KEY}/v2/mcp"
NOTION_MCP_URL = "https://mcp.notion.com/mcp"


async def exa_search(query: str, num_results: int = 5) -> str:
    """Runs a web search via Exa MCP and returns the raw text results
    (title/url/snippet per result, as Exa formats them)."""
    async with streamable_http_client(EXA_MCP_URL) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(
                "web_search_exa", {"query": query, "numResults": num_results}
            )
            texts = [block.text for block in result.content if hasattr(block, "text")]
            return "\n".join(texts)


async def firecrawl_scrape(url: str) -> str:
    """Scrapes one URL via Firecrawl MCP and returns clean Markdown."""
    async with streamable_http_client(FIRECRAWL_MCP_URL) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(
                "firecrawl_scrape", {"url": url, "formats": ["markdown"]}
            )
            for block in result.content:
                if hasattr(block, "text"):
                    payload = json.loads(block.text)
                    return payload["markdown"]
            return ""


async def notion_create_page(title: str, markdown_content: str) -> str:
    """Creates a private Notion page with the given title/content. Returns
    the raw tool result text (which includes the new page's URL)."""
    oauth_provider = await get_oauth_provider(NOTION_MCP_URL, name="notion")
    http_client = http_client_for(oauth_provider)

    async with streamable_http_client(NOTION_MCP_URL, http_client=http_client) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(
                "notion-create-pages",
                {"pages": [{"properties": {"title": title}, "content": markdown_content}]},
            )
            texts = [block.text for block in result.content if hasattr(block, "text")]
            return "\n".join(texts)
