"""
M6: add a human-in-the-loop approval gate after classification.

Same search -> crawl -> classify pipeline as M4, plus one new node:
await_approval. That node calls LangGraph's interrupt() with the proposed
changes and *pauses the graph entirely* -- no more nodes run until
something resumes it with a decision. This is the mechanism that will
protect the Notion/Linear/Slack writes in M7-M9: nothing gets written
until a human has seen exactly what's about to happen and said yes.

Pausing/resuming requires a checkpointer: something that saves the
graph's state to disk/memory so it can be picked back up later, possibly
after the Streamlit script has rerun from scratch. We use InMemorySaver
here (good enough for one dev session; a real deployment would use a
persistent one).
"""

import asyncio
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, StateGraph
from langgraph.types import Command, interrupt

from depguard.m4_graph import search_node, crawl_node, classify_node
from depguard.schemas import VendorChange


class GraphState(TypedDict):
    vendor: str
    url: str
    markdown: str
    changes: list[VendorChange]
    approved: bool
    notion_result: str | None
    linear_results: list[str]


async def await_approval_node(state: GraphState) -> dict:
    # interrupt() pauses the graph right here and hands this payload out to
    # whoever is running it (our Streamlit app). Execution does not continue
    # past this line until the graph is resumed with Command(resume=...).
    decision = interrupt(
        {
            "vendor": state["vendor"],
            "url": state["url"],
            "changes": state["changes"],
        }
    )
    return {"approved": bool(decision)}


async def finalize_node(state: GraphState) -> dict:
    if state["approved"]:
        print(f"[finalize] approved - would now write to Notion/Linear/Slack for {state['vendor']}")
    else:
        print(f"[finalize] rejected - skipping all writes for {state['vendor']}")
    return {}


def build_graph():
    graph = StateGraph(GraphState)
    graph.add_node("search", search_node)
    graph.add_node("crawl", crawl_node)
    graph.add_node("classify", classify_node)
    graph.add_node("await_approval", await_approval_node)
    graph.add_node("finalize", finalize_node)

    graph.set_entry_point("search")
    graph.add_edge("search", "crawl")
    graph.add_edge("crawl", "classify")
    graph.add_edge("classify", "await_approval")
    graph.add_edge("await_approval", "finalize")
    graph.add_edge("finalize", END)

    # A checkpointer is required for interrupt()/resume to work at all: it's
    # what makes the paused state survive between the first ainvoke() call
    # and the later one that resumes it. By default it can't serialize our
    # own Pydantic classes (VendorChange, Severity), so we explicitly allow
    # them instead of silently depending on a soon-to-be-removed fallback.
    serde = JsonPlusSerializer(
        allowed_msgpack_modules=[("depguard.schemas", "VendorChange"), ("depguard.schemas", "Severity")]
    )
    checkpointer = InMemorySaver(serde=serde)
    return graph.compile(checkpointer=checkpointer)


async def main() -> None:
    """Command-line demo of the pause/resume cycle, no Streamlit involved."""
    app = build_graph()
    config = {"configurable": {"thread_id": "demo-1"}}

    result = await app.ainvoke({"vendor": "Stripe"}, config=config)

    if "__interrupt__" in result:
        payload = result["__interrupt__"][0].value
        print(f"\n--- PAUSED FOR APPROVAL ---")
        print(f"Vendor: {payload['vendor']}")
        print(f"Source: {payload['url']}")
        print(f"{len(payload['changes'])} proposed change(s):")
        for c in payload["changes"]:
            print(f"  - [{c.severity.value}] {c.title}")

        answer = input("\nApprove? (y/n): ").strip().lower() == "y"
        final = await app.ainvoke(Command(resume=answer), config=config)
        print("\n--- RESUMED ---")
        print(final)
    else:
        print("No approval needed (nothing found).")


if __name__ == "__main__":
    asyncio.run(main())
