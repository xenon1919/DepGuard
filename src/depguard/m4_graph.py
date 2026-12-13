"""
M4: wire search -> crawl -> classify into one LangGraph graph.

Up to now M1/M2/M3 were three independent scripts. This milestone connects
them as three nodes sharing one state object, run in sequence by LangGraph.
Still read-only, still one vendor, still just printing output -- the point
here is the *orchestration*, not new capability.
"""

import asyncio
import re
from typing import TypedDict

from langgraph.graph import END, StateGraph

from depguard.classify import classify_changes
from depguard.mcp_clients import exa_search, firecrawl_scrape
from depguard.schemas import VendorChange


class GraphState(TypedDict):
    vendor: str
    url: str
    markdown: str
    changes: list[VendorChange]


async def search_node(state: GraphState) -> dict:
    print(f"[search] searching for {state['vendor']} changelog...")
    raw_results = await exa_search(f"{state['vendor']} API changelog breaking changes")

    urls = [u.rstrip(").,") for u in re.findall(r"https?://\S+", raw_results)]

    # The first result is often a generic index/nav page with no real
    # content. Prefer a URL that looks like a specific changelog entry
    # (e.g. /changelog/basil) over a bare /changelog index.
    specific = [u for u in urls if re.search(r"changelog/\w", u)]
    url = specific[0] if specific else (urls[0] if urls else "")
    print(f"[search] picked URL: {url}")
    return {"url": url}


async def crawl_node(state: GraphState) -> dict:
    print(f"[crawl] scraping {state['url']}...")
    try:
        markdown = await firecrawl_scrape(state["url"])
    except Exception as exc:
        print(f"[crawl] failed ({exc}); continuing with empty content")
        markdown = ""
    print(f"[crawl] got {len(markdown)} characters of markdown")
    return {"markdown": markdown}


async def classify_node(state: GraphState) -> dict:
    print("[classify] asking Gemini to extract changes...")
    # Cap the input so we don't blow past context/cost on a huge page, but
    # keep enough headroom that real content past the nav/header isn't cut off.
    result = classify_changes(state["vendor"], state["markdown"][:60000])
    return {"changes": result.changes}


def build_graph():
    graph = StateGraph(GraphState)
    graph.add_node("search", search_node)
    graph.add_node("crawl", crawl_node)
    graph.add_node("classify", classify_node)

    graph.set_entry_point("search")
    graph.add_edge("search", "crawl")
    graph.add_edge("crawl", "classify")
    graph.add_edge("classify", END)

    return graph.compile()


async def main() -> None:
    app = build_graph()
    final_state = await app.ainvoke({"vendor": "Stripe"})

    print(f"\n=== {len(final_state['changes'])} changes found ===\n")
    for change in final_state["changes"]:
        print(f"[{change.severity.value.upper()}] {change.title}")
        print(f"  effective: {change.effective_date} | breaking: {change.breaking}")
        print(f"  {change.summary}\n")


if __name__ == "__main__":
    asyncio.run(main())
