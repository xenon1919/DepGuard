"""Formats a VendorChangeList into the migration-brief markdown written to Notion."""

from datetime import date

from depguard.schemas import VendorChange

SEVERITY_EMOJI = {
    "critical": "[CRITICAL]",
    "high": "[HIGH]",
    "medium": "[MEDIUM]",
    "low": "[LOW]",
}


def build_migration_brief(vendor: str, source_url: str, changes: list[VendorChange]) -> tuple[str, str]:
    """Returns (title, markdown_content) for a Notion page."""
    title = f"DepGuard Migration Brief: {vendor} ({date.today().isoformat()})"

    lines = [
        f"# {vendor} vendor change audit",
        f"Source: {source_url}",
        f"Audited: {date.today().isoformat()}",
        f"Changes found: {len(changes)}",
        "",
    ]

    for change in changes:
        tag = SEVERITY_EMOJI.get(change.severity.value, "")
        lines.append(f"## {tag} {change.title}")
        lines.append(f"- Severity: {change.severity.value}")
        lines.append(f"- Breaking: {change.breaking}")
        lines.append(f"- Effective date: {change.effective_date}")
        lines.append("")
        lines.append(change.summary)
        lines.append("")

    return title, "\n".join(lines)
