"""Streamlit UI for the reconciliation graph, replacing the CLI y/n prompt
in run.py with Approve/Reject buttons. Same graph, same nodes -- this file
only changes how the human_approval interrupt is presented and resumed."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from src.correlate import build_cases
from src.execution import LEDGER_PATH
from src.graph import build_graph
from src.parsing import load_returns, load_transactions
from src.report import build_audit_trail, save_audit_trail, summarize_statuses

DATA_DIR = Path(__file__).parent / "data"

st.set_page_config(page_title="Payment Reconciliation", page_icon="\U0001F3E6", layout="wide")
st.title("Multi-Agent Payment Reconciliation")
st.caption("Deterministic parse/triage/policy + bounded LLM investigators + human-in-the-loop approval")


@st.cache_resource
def get_graph():
    return build_graph().compile(checkpointer=MemorySaver())


def load_cases():
    if not (DATA_DIR / "ach_originated.csv").exists():
        from data.generate_dummy_data import main as generate_dummy_data
        generate_dummy_data()
    transactions = load_transactions(DATA_DIR / "ach_originated.csv")
    returns = load_returns(DATA_DIR / "ach_returns.csv")
    return build_cases(transactions, returns)


def reset_batch():
    if LEDGER_PATH.exists():
        LEDGER_PATH.unlink()
    st.session_state.cases = load_cases()
    st.session_state.index = 0
    st.session_state.results = []
    st.session_state.pending = None
    st.cache_resource.clear()


if "cases" not in st.session_state:
    reset_batch()

graph = get_graph()
cases = st.session_state.cases

with st.sidebar:
    st.header("Batch")
    st.write(f"{len(cases)} exception cases loaded from `data/ach_returns.csv`.")
    if st.button("Restart batch"):
        reset_batch()
        st.rerun()

st.progress(min(st.session_state.index, len(cases)) / max(len(cases), 1))
st.write(f"Case {min(st.session_state.index + 1, len(cases))} of {len(cases)}")

# Drive the graph forward: tier A/D cases resolve with no human input, so we
# advance through them automatically and only stop the loop when we hit a
# tier B/C case's human_approval interrupt (or reach the end of the batch).
while st.session_state.pending is None and st.session_state.index < len(cases):
    case = cases[st.session_state.index]
    config = {"configurable": {"thread_id": case.case_id}}
    with st.spinner(f"Processing {case.case_id} ({case.return_code})..."):
        result = graph.invoke({"case": case}, config=config)
    if "__interrupt__" in result:
        st.session_state.pending = (case.case_id, config, result["__interrupt__"][0].value)
    else:
        st.session_state.results.append(result)
        st.session_state.index += 1

if st.session_state.pending is not None:
    case_id, config, payload = st.session_state.pending
    st.subheader(f"Approval required: {payload['case_id']} ({payload['return_code']})")

    col1, col2 = st.columns(2)
    col1.metric("Proposed action", payload["proposed_action"])
    col2.metric("Confidence", f"{payload['confidence']:.0%}")

    st.write("**Policy reason**")
    st.info(payload["policy_reason"])
    st.write("**Rationale**")
    st.write(payload["rationale"])
    st.write("**Evidence**")
    for ref in payload["evidence_refs"]:
        st.code(ref, language="text")

    approve_col, reject_col = st.columns(2)
    decision = None
    if approve_col.button("Approve", type="primary", use_container_width=True):
        decision = "approve"
    if reject_col.button("Reject", use_container_width=True):
        decision = "reject"

    if decision is not None:
        with st.spinner("Executing and verifying..."):
            result = graph.invoke(Command(resume=decision), config=config)
        st.session_state.results.append(result)
        st.session_state.index += 1
        st.session_state.pending = None
        st.rerun()

elif cases and st.session_state.index >= len(cases):
    st.success("Batch complete.")
    audit_trail = build_audit_trail(st.session_state.results)
    counts = summarize_statuses(st.session_state.results)

    st.subheader("Batch summary")
    st.write(counts)

    st.subheader("Per-case audit trail")
    st.dataframe(pd.DataFrame(audit_trail), use_container_width=True, hide_index=True)

    if st.button("Save audit trail to data/audit_trail.json"):
        path = save_audit_trail(audit_trail)
        st.success(f"Saved to {path}")
