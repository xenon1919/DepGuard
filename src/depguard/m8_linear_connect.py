"""M8 step 1: get the OAuth handshake with Linear's MCP server working and list its tools."""

import asyncio

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from depguard.oauth import get_oauth_provider, http_client_for

LINEAR_MCP_URL = "https://mcp.linear.app/mcp"


async def main() -> None:
    oauth_provider = await get_oauth_provider(LINEAR_MCP_URL, name="linear", port=8766)
    http_client = http_client_for(oauth_provider)

    async with streamable_http_client(LINEAR_MCP_URL, http_client=http_client) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print("=== Tools Linear's MCP server exposes ===")
            for tool in tools.tools:
                print(f"- {tool.name}: {(tool.description or '')[:100]}")


if __name__ == "__main__":
    asyncio.run(main())
