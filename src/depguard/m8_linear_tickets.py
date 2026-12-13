"""
M8: file a Linear ticket per breaking change found, skipping any that
already exist (so re-running the same audit later doesn't spam duplicate
tickets for changes we already know about).
"""

import asyncio

from depguard.m4_graph import build_graph
from depguard.mcp_clients import linear_create_issue, linear_issue_exists
from depguard.schemas import Severity, VendorChange

TEAM = "RAM"  # Linear team name/key to file tickets into

# Severity -> Linear priority (0=None, 1=Urgent, 2=High, 3=Medium, 4=Low)
PRIORITY_MAP = {
    Severity.CRITICAL: 1,
    Severity.HIGH: 2,
    Severity.MEDIUM: 3,
    Severity.LOW: 4,
}


def ticket_title(vendor: str, change: VendorChange) -> str:
    # A deterministic title is the dedup key: same vendor + same change
    # title always produces the exact same ticket title, so the exists
    # check can find it on a later run.
    return f"[{vendor}] {change.title}"


def ticket_description(change: VendorChange) -> str:
    return (
        f"**Severity:** {change.severity.value}\n"
        f"**Breaking:** {change.breaking}\n"
        f"**Effective date:** {change.effective_date}\n\n"
        f"{change.summary}"
    )


async def file_tickets(vendor: str, changes: list[VendorChange]) -> None:
    for change in changes:
        title = ticket_title(vendor, change)

        if await linear_issue_exists(TEAM, search_text=change.title, exact_title=title):
            print(f"[skip] already filed: {title}")
            continue

        result = await linear_create_issue(
            TEAM, title, ticket_description(change), PRIORITY_MAP[change.severity]
        )
        print(f"[filed] {title}\n  {result}")


async def main() -> None:
    app = build_graph()
    final_state = await app.ainvoke({"vendor": "Stripe"})

    changes = final_state["changes"]
    if not changes:
        print("No changes found - nothing to file.")
        return

    await file_tickets("Stripe", changes)


if __name__ == "__main__":
    asyncio.run(main())
