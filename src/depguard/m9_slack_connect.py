"""
M9 step 1: get the OAuth handshake with Slack's MCP server working and list
its tools.

STATUS: blocked on external setup, not our code. Unlike Notion and Linear,
Slack's MCP server does not support RFC 7591 Dynamic Client Registration --
its OAuth metadata (https://mcp.slack.com/.well-known/oauth-authorization-server)
has no `registration_endpoint` at all, and its token endpoint requires
`client_secret_post` (a confidential client with a real client_secret),
not the public/PKCE-only flow Notion and Linear accepted.

Concretely this means: before this script can work, someone has to
manually create a Slack App at https://api.slack.com/apps, configure a
redirect URI, and obtain a client_id + client_secret -- there's no way to
register programmatically the way get_oauth_provider() does for the other
two servers. oauth.py would also need a client_metadata.token_endpoint_auth_method
of "client_secret_post" plus the real client_id/secret, instead of "none".

Deliberately left unfinished rather than worked around with a plain
Incoming Webhook, so this stays an honest record of a real external
dependency, not a silent swap for something simpler than what the PRD
specifies.
"""

import asyncio

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from depguard.oauth import get_oauth_provider, http_client_for

SLACK_MCP_URL = "https://mcp.slack.com/mcp"


async def main() -> None:
    oauth_provider = await get_oauth_provider(SLACK_MCP_URL, name="slack", port=8767)
    http_client = http_client_for(oauth_provider)

    async with streamable_http_client(SLACK_MCP_URL, http_client=http_client) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print("=== Tools Slack's MCP server exposes ===")
            for tool in tools.tools:
                print(f"- {tool.name}: {(tool.description or '')[:100]}")


if __name__ == "__main__":
    asyncio.run(main())
