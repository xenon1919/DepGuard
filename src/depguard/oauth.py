"""
M7: a reusable OAuth client for remote MCP servers that need it.

Exa and Firecrawl authenticated with a static API key baked into the URL.
Notion (and later Linear, Slack) don't work that way -- they use the full
MCP OAuth flow: the client registers itself with the server, opens a
browser for the user to log in and approve access, and gets back an
access token (plus a refresh token) to use from then on.

This module implements the three pieces the MCP SDK's OAuthClientProvider
needs from us:
  1. TokenStorage  - where to persist the client registration + tokens
                      between runs, so we don't re-authorize every time.
  2. redirect_handler - how to show the user the authorization URL.
  3. callback_handler - how to receive the "you're authorized" redirect
                      Notion sends back, which requires a tiny local
                      HTTP server listening for that one request.
"""

import asyncio
import json
import webbrowser
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import mcp.client.auth.oauth2 as _oauth2
from mcp.client.auth import OAuthClientProvider
from mcp.client.auth.exceptions import OAuthFlowError
from mcp.client.streamable_http import create_mcp_http_client
from mcp.shared.auth import (
    AuthorizationCodeResult,
    OAuthClientInformationFull,
    OAuthClientMetadata,
    OAuthToken,
)

TOKEN_DIR = Path(".mcp_auth")

# The MCP SDK strictly enforces RFC 9207: if the authorization server's
# metadata advertises `authorization_response_iss_parameter_supported`, it
# rejects any redirect that omits the `iss` param. Notion's MCP server
# advertises that support but doesn't actually send `iss` back on redirect
# -- a real interop gap on their end, not something we're misconfiguring.
# We keep the genuinely important check (reject a *mismatched* iss, which
# would indicate a mix-up/attack) and only relax the "omitted but
# advertised" case.
_original_validate_iss = _oauth2.validate_authorization_response_iss


def _lenient_validate_iss(iss, oauth_metadata) -> None:
    if iss is None:
        return  # tolerate omission; still reject below if iss is present and wrong
    expected = str(oauth_metadata.issuer) if oauth_metadata else None
    if iss != expected:
        raise OAuthFlowError(f"Authorization response iss mismatch: {iss} != {expected}")


_oauth2.validate_authorization_response_iss = _lenient_validate_iss


class FileTokenStorage:
    """Persists OAuth client registration + tokens as a local JSON file,
    one per MCP server, so re-running the app doesn't trigger a fresh
    browser login every time."""

    def __init__(self, name: str):
        self.path = TOKEN_DIR / f"{name}.json"

    def _load(self) -> dict:
        if self.path.exists():
            return json.loads(self.path.read_text())
        return {}

    def _save(self, data: dict) -> None:
        TOKEN_DIR.mkdir(exist_ok=True)
        self.path.write_text(json.dumps(data, default=str))

    async def get_tokens(self) -> OAuthToken | None:
        data = self._load()
        return OAuthToken.model_validate(data["tokens"]) if "tokens" in data else None

    async def set_tokens(self, tokens: OAuthToken) -> None:
        data = self._load()
        data["tokens"] = tokens.model_dump()
        self._save(data)

    async def get_client_info(self) -> OAuthClientInformationFull | None:
        data = self._load()
        return (
            OAuthClientInformationFull.model_validate(data["client_info"])
            if "client_info" in data
            else None
        )

    async def set_client_info(self, client_info: OAuthClientInformationFull) -> None:
        data = self._load()
        data["client_info"] = client_info.model_dump()
        self._save(data)


async def _wait_for_callback(port: int) -> AuthorizationCodeResult:
    """Runs a one-shot local HTTP server that catches the OAuth redirect
    (http://localhost:<port>/callback?code=...&state=...), replies with a
    plain "you can close this" page, and returns the code it captured."""
    result_future: asyncio.Future[AuthorizationCodeResult] = asyncio.get_event_loop().create_future()

    async def handle_connection(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        request_line = await reader.readline()
        try:
            _, path, _ = request_line.decode().split(" ", 2)
        except ValueError:
            writer.close()
            return
        while True:
            line = await reader.readline()
            if line in (b"\r\n", b""):
                break

        params = parse_qs(urlparse(path).query)
        body = b"<html><body>Authorized. You can close this tab and return to the app.</body></html>"
        writer.write(
            b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: "
            + str(len(body)).encode()
            + b"\r\n\r\n"
            + body
        )
        await writer.drain()
        writer.close()

        code = params.get("code", [None])[0]
        state = params.get("state", [None])[0]
        if code and not result_future.done():
            result_future.set_result(AuthorizationCodeResult(code=code, state=state))

    server = await asyncio.start_server(handle_connection, "localhost", port)
    try:
        return await asyncio.wait_for(result_future, timeout=300)
    finally:
        server.close()
        await server.wait_closed()


async def get_oauth_provider(server_url: str, name: str, port: int = 8765) -> OAuthClientProvider:
    """Builds an OAuthClientProvider for one remote MCP server.

    On first use (no stored tokens yet) this will open a browser window for
    the user to log in to the service and approve access. After that, the
    stored refresh token lets future runs skip the browser entirely.
    """
    redirect_uri = f"http://localhost:{port}/callback"

    async def redirect_handler(auth_url: str) -> None:
        print(f"\nOpening browser for {name} authorization:\n{auth_url}\n")
        webbrowser.open(auth_url)

    async def callback_handler() -> AuthorizationCodeResult:
        return await _wait_for_callback(port)

    client_metadata = OAuthClientMetadata(
        redirect_uris=[redirect_uri],
        client_name="DepGuard",
        grant_types=["authorization_code", "refresh_token"],
        token_endpoint_auth_method="none",
    )

    return OAuthClientProvider(
        server_url=server_url,
        client_metadata=client_metadata,
        storage=FileTokenStorage(name),
        redirect_handler=redirect_handler,
        callback_handler=callback_handler,
    )


def http_client_for(oauth_provider: OAuthClientProvider):
    """An httpx client pre-wired with the OAuth provider as its auth -- this
    is what makes every request to the MCP server automatically carry (and
    refresh, when needed) the right bearer token."""
    return create_mcp_http_client(auth=oauth_provider)
