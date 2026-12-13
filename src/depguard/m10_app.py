"""
M10: the real DepGuard app -- the PRD's end-to-end workflow, minus Slack.

Enter a list of vendors -> for each, search/crawl/classify runs
automatically -> the graph pauses and shows you exactly what it found ->
you approve or reject per vendor -> approved vendors get a real Notion
migration brief and deduped Linear tickets.
"""

import asyncio

import streamlit as st
from langgraph.types import Command

from depguard.m10_graph import build_graph

st.set_page_config(page_title="DepGuard", page_icon="shield")
st.title("DepGuard")
st.caption("Vendor API changelog & policy drift agent - search, crawl, classify, approve, write")

if "app" not in st.session_state:
    st.session_state.app = build_graph()
if "pending" not in st.session_state:
    st.session_state.pending = {}  # vendor -> interrupt payload
if "thread_ids" not in st.session_state:
    st.session_state.thread_ids = {}  # vendor -> thread_id
if "done" not in st.session_state:
    st.session_state.done = {}  # vendor -> final result dict


def config_for(vendor: str) -> dict:
    return {"configurable": {"thread_id": st.session_state.thread_ids[vendor]}}


vendors_text = st.text_area("Vendors to audit (one per line)", value="Stripe", height=80)
run_clicked = st.button("Run audit", type="primary")

if run_clicked:
    vendors = [v.strip() for v in vendors_text.splitlines() if v.strip()]
    for vendor in vendors:
        thread_id = f"{vendor}-{id(object())}"
        st.session_state.thread_ids[vendor] = thread_id
        with st.spinner(f"Searching, crawling, and classifying {vendor}..."):
            result = asyncio.run(st.session_state.app.ainvoke({"vendor": vendor}, config=config_for(vendor)))
        if "__interrupt__" in result:
            st.session_state.pending[vendor] = result["__interrupt__"][0].value
        else:
            st.session_state.done[vendor] = {"changes": [], "notion_result": None, "linear_results": []}

# Pending approvals
for vendor, payload in list(st.session_state.pending.items()):
    st.divider()
    st.warning(f"**{vendor}**: {len(payload['changes'])} change(s) awaiting approval")
    st.caption(f"Source: {payload['url']}")

    for change in payload["changes"]:
        with st.container(border=True):
            st.markdown(f"**{change.title}**")
            st.caption(f"severity: {change.severity.value} | breaking: {change.breaking}")
            st.write(change.summary)

    col1, col2 = st.columns(2)
    approve = col1.button(f"Approve {vendor}", key=f"approve-{vendor}", type="primary")
    reject = col2.button(f"Reject {vendor}", key=f"reject-{vendor}")

    if approve or reject:
        with st.spinner(f"{'Writing to Notion/Linear' if approve else 'Discarding'} for {vendor}..."):
            final = asyncio.run(
                st.session_state.app.ainvoke(Command(resume=approve), config=config_for(vendor))
            )
        st.session_state.done[vendor] = {
            "changes": payload["changes"],
            "notion_result": final.get("notion_result"),
            "linear_results": final.get("linear_results", []),
            "rejected": not approve,
        }
        del st.session_state.pending[vendor]
        st.rerun()

# Completed results
for vendor, result in st.session_state.done.items():
    st.divider()
    if result.get("rejected"):
        st.error(f"**{vendor}**: rejected, nothing written")
    elif not result["changes"]:
        st.info(f"**{vendor}**: no breaking changes found")
    else:
        st.success(f"**{vendor}**: {len(result['changes'])} change(s) written")
        if result["notion_result"]:
            st.write("Notion brief created.")
        for line in result["linear_results"]:
            st.caption(line[:200])
