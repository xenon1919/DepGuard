"""
M6: Streamlit UI for the human-in-the-loop approval gate.

Kept separate from m5_app.py (single vendor, not a list) so this milestone
stays focused on one new idea: the graph pausing mid-run and a browser
click resuming it. M7+ will fold this gate back into the multi-vendor app
once there's something real to approve writes for.
"""

import asyncio

import streamlit as st

from depguard.m6_graph import build_graph
from langgraph.types import Command

st.set_page_config(page_title="DepGuard - Approval Gate", page_icon="(pause)")
st.title("DepGuard: approval gate demo")
st.caption("search -> crawl -> classify -> PAUSE for approval -> finalize")

# The compiled graph (and its in-memory checkpointer) must survive across
# Streamlit reruns for the same browser session, or the paused state would
# be lost the moment the script re-executes. st.session_state is Streamlit's
# mechanism for exactly that.
if "app" not in st.session_state:
    st.session_state.app = build_graph()
if "thread_id" not in st.session_state:
    st.session_state.thread_id = None
if "pending" not in st.session_state:
    st.session_state.pending = None  # holds the interrupt payload while waiting


def config_for(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


vendor = st.text_input("Vendor to audit", value="Stripe")

if st.session_state.pending is None:
    if st.button("Run audit", type="primary"):
        thread_id = f"{vendor}-{id(object())}"
        st.session_state.thread_id = thread_id
        with st.spinner(f"Searching, crawling, and classifying {vendor}..."):
            result = asyncio.run(
                st.session_state.app.ainvoke({"vendor": vendor}, config=config_for(thread_id))
            )
        if "__interrupt__" in result:
            st.session_state.pending = result["__interrupt__"][0].value
        else:
            st.info("No changes found - nothing to approve.")
        st.rerun()

else:
    payload = st.session_state.pending
    st.warning(f"Awaiting approval for **{payload['vendor']}** before any writes happen.")
    st.caption(f"Source: {payload['url']}")

    for change in payload["changes"]:
        with st.container(border=True):
            st.markdown(f"**{change.title}**")
            st.caption(f"severity: {change.severity.value} | breaking: {change.breaking}")
            st.write(change.summary)

    col1, col2 = st.columns(2)
    with col1:
        approve_clicked = st.button("Approve - proceed to writes", type="primary")
    with col2:
        reject_clicked = st.button("Reject - discard")

    if approve_clicked or reject_clicked:
        decision = approve_clicked
        with st.spinner("Resuming graph..."):
            final = asyncio.run(
                st.session_state.app.ainvoke(
                    Command(resume=decision), config=config_for(st.session_state.thread_id)
                )
            )
        st.session_state.pending = None
        if decision:
            st.success(f"Approved. (Writes to Notion/Linear/Slack come in later milestones.)")
        else:
            st.error("Rejected. Nothing will be written.")
