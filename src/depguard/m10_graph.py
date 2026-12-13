"""
M10: the real end-to-end graph -- same as M6, but finalize_node now does
the actual writes (Notion brief + deduped Linear tickets) instead of just
printing what it would do. This is the complete pipeline the PRD describes,
minus Slack (blocked on external app registration, see m9_slack_connect.py).
"""

import asyncio

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, StateGraph
from langgraph.types import Command, interrupt

from depguard.brief import build_migration_brief
from depguard.m4_graph import classify_node, crawl_node, search_node
from depguard.m6_graph import GraphState
from depguard.m8_linear_tickets import PRIORITY_MAP, TEAM, ticket_description, ticket_title
from depguard.mcp_clients import linear_create_issue, linear_issue_exists, notion_create_page


async def await_approval_node(state: GraphState) -> dict:
    decision = interrupt(
        {"vendor": state["vendor"], "url": state["url"], "changes": state["changes"]}
    )
    return {"approved": bool(decision)}


async def finalize_node(state: GraphState) -> dict:
    if not state["approved"]:
        print(f"[finalize] rejected - skipping all writes for {state['vendor']}")
        return {"notion_result": None, "linear_results": []}

    vendor = state["vendor"]
    changes = state["changes"]

    title, markdown = build_migration_brief(vendor, state["url"], changes)
    notion_result = await notion_create_page(title, markdown)
    print(f"[finalize] wrote Notion brief for {vendor}")

    linear_results = []
    for change in changes:
        issue_title = ticket_title(vendor, change)
        if await linear_issue_exists(TEAM, search_text=change.title, exact_title=issue_title):
            linear_results.append(f"[skip] already filed: {issue_title}")
            continue
        result = await linear_create_issue(
            TEAM, issue_title, ticket_description(change), PRIORITY_MAP[change.severity]
        )
        linear_results.append(result)
    print(f"[finalize] filed {len(linear_results)} Linear ticket(s) for {vendor}")

    return {"notion_result": notion_result, "linear_results": linear_results}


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

    serde = JsonPlusSerializer(
        allowed_msgpack_modules=[("depguard.schemas", "VendorChange"), ("depguard.schemas", "Severity")]
    )
    checkpointer = InMemorySaver(serde=serde)
    return graph.compile(checkpointer=checkpointer)


async def main() -> None:
    """CLI smoke test: one vendor, auto-approved, real writes."""
    app = build_graph()
    config = {"configurable": {"thread_id": "m10-demo"}}

    result = await app.ainvoke({"vendor": "Stripe"}, config=config)
    if "__interrupt__" not in result:
        print("No changes found.")
        return

    payload = result["__interrupt__"][0].value
    print(f"{len(payload['changes'])} change(s) found for {payload['vendor']}, auto-approving...")
    final = await app.ainvoke(Command(resume=True), config=config)
    print("Notion:", final["notion_result"])
    print("Linear:", final["linear_results"])


if __name__ == "__main__":
    asyncio.run(main())
