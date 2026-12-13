# DepGuard

An autonomous agent that audits vendor API changelogs for breaking changes, deprecations, and pricing/policy updates, then turns findings into a Notion migration brief and prioritized Linear tickets — with a human approval gate before anything gets written.

Built on the Model Context Protocol (MCP): instead of hand-written API wrappers per vendor, the agent connects to official remote MCP servers (Exa, Firecrawl, Notion, Linear) and discovers their tools at runtime.

## What it does

1. You give it a vendor name (e.g. "Stripe").
2. **Search** (Exa MCP) finds the vendor's changelog page.
3. **Crawl** (Firecrawl MCP) scrapes it to clean Markdown.
4. **Classify** (Gemini, schema-enforced via Pydantic) extracts every distinct change with a severity (critical/high/medium/low), whether it's breaking, and an effective date.
5. The graph **pauses** and shows you exactly what it found.
6. You **approve or reject** in the browser.
7. On approval: a migration brief is written to **Notion**, and one deduped ticket per change is filed in **Linear** (re-running the same audit later won't create duplicates).

## Architecture

```
Streamlit UI (m10_app.py)
        |
LangGraph state machine (m10_graph.py)
  search -> crawl -> classify -> [pause for human approval] -> write
        |
MCP Client Layer (mcp_clients.py, oauth.py)
        |
Exa MCP | Firecrawl MCP | Notion MCP | Linear MCP
```

- **Exa / Firecrawl** authenticate with a static API key.
- **Notion / Linear** use full OAuth (dynamic client registration, browser-based authorization, local callback server) via `oauth.py`. Tokens persist in `.mcp_auth/` (gitignored) so you only authorize once.
- **LangGraph's `interrupt()`** pauses the entire graph before any write happens; a checkpointer persists the paused state so a separate button click in the browser can resume it.
- **Gemini's structured output** (`response_schema`) forces every classification into a validated `VendorChange` Pydantic model — no free-text parsing.

## Setup

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
cp .env.example .env
```

Fill in `.env` with:
- `GEMINI_API_KEY` — from [aistudio.google.com/apikey](https://aistudio.google.com/apikey)
- `EXA_API_KEY` — from [exa.ai](https://exa.ai)
- `FIRECRAWL_API_KEY` — from [firecrawl.dev](https://firecrawl.dev)

Notion and Linear don't need keys in `.env` — the app opens your browser to authorize them the first time it needs to.

## Running it

```bash
uv run streamlit run src/depguard/m10_app.py
```

Enter one or more vendor names (one per line), click **Run audit**, review the proposed changes per vendor, and click **Approve** or **Reject**.

The first time it needs Notion or Linear, a browser window will open for you to log in and grant access. After that, it reuses the stored token.

## Project structure

Each `mN_*.py` file corresponds to a development milestone (see below) and is runnable on its own — they were built incrementally as standalone proofs before being combined.

| File | Purpose |
|---|---|
| `config.py` | Loads `.env` |
| `oauth.py` | Reusable OAuth client for MCP servers that need it (Notion, Linear) |
| `mcp_clients.py` | Thin wrappers around each MCP server's tool calls |
| `schemas.py` | Pydantic models (`VendorChange`, `Severity`) — the contract for LLM output |
| `classify.py` | Gemini structured-output extraction, with retry on transient 503s |
| `brief.py` | Formats a list of changes into Notion migration-brief Markdown |
| `m4_graph.py` | Core LangGraph pipeline: search → crawl → classify |
| `m6_graph.py` | Adds the `interrupt()`-based human approval gate |
| `m8_linear_tickets.py` | Linear ticket filing with dedup logic |
| `m10_graph.py` / `m10_app.py` | **The real app** — everything combined |

## Development history (milestones)

- **M0** — Project skeleton (`uv`, env config)
- **M1** — Raw MCP client against Exa: tool discovery + search
- **M2** — Firecrawl MCP: scrape a URL to Markdown
- **M3** — Gemini + Pydantic: schema-enforced change extraction
- **M4** — LangGraph: search → crawl → classify as one pipeline
- **M5** — Streamlit UI over multiple vendors
- **M6** — Human-in-the-loop approval gate (`interrupt()` + checkpointer)
- **M7** — OAuth client + real Notion writes
- **M8** — Linear ticket filing with dedup
- **M9** — Slack: **blocked**. Slack's MCP server doesn't support RFC 7591 Dynamic Client Registration and requires a confidential client (`client_secret_post`), unlike Notion/Linear. Finishing it requires manually registering a Slack App at [api.slack.com/apps](https://api.slack.com/apps) to get a `client_id`/`client_secret`. Documented in `m9_slack_connect.py`.
- **M10** — Everything combined into one working app

## Known limitations

- Slack digest is not wired in (see M9 above).
- Vendor discovery picks a URL heuristically from search results; it can occasionally land on a less-detailed page.
- Gemini's extraction isn't fully deterministic — re-running the same audit can surface a slightly different subset of changes from the same source page.
- The Linear dedup check is keyed on an exact, deterministic ticket title; if Gemini phrases the same underlying change differently across runs, it won't be recognized as a duplicate.
- Uses an in-memory LangGraph checkpointer, so pending approvals are lost if the app restarts.
