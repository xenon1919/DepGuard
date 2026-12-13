"""
M5: put a Streamlit UI in front of the M4 graph, and run it over a list of
vendors instead of one hardcoded one.

Still read-only -- no Notion/Linear/Slack writes yet, no approval gate.
This milestone is purely about: (1) a browser UI collecting input instead
of us hardcoding it, and (2) running the same graph once per vendor.
"""

import asyncio

import streamlit as st

from depguard.m4_graph import build_graph

st.set_page_config(page_title="DepGuard", page_icon="🛡️")
st.title("DepGuard")
st.caption("Vendor API changelog & policy drift audit")

vendors_text = st.text_area(
    "Vendors to audit (one per line)",
    value="Stripe\nSupabase\nTwilio",
    height=100,
)

run_clicked = st.button("Run audit", type="primary")

SEVERITY_COLOR = {
    "critical": "🔴",
    "high": "🟠",
    "medium": "🟡",
    "low": "🟢",
}


async def run_for_vendor(vendor: str) -> dict:
    app = build_graph()
    return await app.ainvoke({"vendor": vendor})


if run_clicked:
    vendors = [v.strip() for v in vendors_text.splitlines() if v.strip()]

    if not vendors:
        st.warning("Enter at least one vendor name.")
    else:
        for vendor in vendors:
            with st.status(f"Auditing {vendor}...", expanded=True) as status:
                st.write("Searching for changelog...")
                try:
                    final_state = asyncio.run(run_for_vendor(vendor))
                except Exception as exc:
                    status.update(label=f"{vendor}: failed", state="error")
                    st.error(f"Audit failed for {vendor}: {exc}")
                    continue

                st.write(f"Source: {final_state.get('url', 'unknown')}")
                changes = final_state.get("changes", [])

                if not changes:
                    status.update(label=f"{vendor}: no breaking changes found", state="complete")
                    continue

                status.update(
                    label=f"{vendor}: {len(changes)} change(s) found", state="complete"
                )
                for change in changes:
                    icon = SEVERITY_COLOR.get(change.severity.value, "⚪")
                    with st.container(border=True):
                        st.markdown(f"{icon} **{change.title}**")
                        st.caption(
                            f"severity: {change.severity.value} | "
                            f"breaking: {change.breaking} | "
                            f"effective: {change.effective_date}"
                        )
                        st.write(change.summary)
