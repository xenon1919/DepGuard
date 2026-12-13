"""
M7: run the real discovery pipeline for one vendor, then write an actual
migration brief to Notion. This is the project's first real *write* -- the
whole point of the approval gate from M6 is to protect exactly this step.
"""

import asyncio

from depguard.brief import build_migration_brief
from depguard.m4_graph import build_graph
from depguard.mcp_clients import notion_create_page


async def main() -> None:
    app = build_graph()
    final_state = await app.ainvoke({"vendor": "Stripe"})

    changes = final_state["changes"]
    if not changes:
        print("No changes found - nothing to write.")
        return

    title, markdown = build_migration_brief("Stripe", final_state["url"], changes)
    print(f"=== Writing to Notion: {title} ===")

    result_text = await notion_create_page(title, markdown)
    print(result_text)


if __name__ == "__main__":
    asyncio.run(main())
