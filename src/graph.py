"""LangGraph StateGraph wiring the full case pipeline.

Trust-boundary map (mirrors architecture report section 6.2):
  DETERMINISTIC : triage, policy_gate, execute, verify_node
  BOUNDED LLM   : account_identity_investigator, funds_timing_investigator,
                  authorization_compliance_investigator, resolution_planner
  HITL          : human_approval (interrupt)

Flow: triage -> {specialist by category} -> resolution_planner -> policy_gate
      -> {execute directly if "auto", else human_approval} -> execute -> verify_node
      -> (denied cases skip straight to a terminal CLOSED status)
"""

from typing import Literal, TypedDict

from langgraph.graph import END, StateGraph
from langgraph.types import interrupt

from src.agents import (
    account_identity_investigator,
    authorization_compliance_investigator,
    funds_timing_investigator,
    resolution_planner,
)
from src.execution import action_digest, execute as execute_command, issue_command, verify as verify_command
from src.policy import policy_gate
from src.schemas import ApprovalRecord, CaseStatus, Category, ExceptionCase, PolicyResult, ProposedAction


class CaseState(TypedDict, total=False):
    case: ExceptionCase
    proposal: ProposedAction
    policy_result: PolicyResult
    approval: ApprovalRecord | None
    command: dict | None
    status: CaseStatus


_SPECIALISTS = {
    Category.ACCOUNT_IDENTITY: account_identity_investigator,
    Category.FUNDS_TIMING: funds_timing_investigator,
    Category.AUTHORIZATION_COMPLIANCE: authorization_compliance_investigator,
}


def triage(state: CaseState) -> CaseState:
    # Deterministic: category/tier already assigned in correlate.py via the
    # exact taxonomy lookup. This node just marks the case as investigating.
    case = state["case"].model_copy(update={"status": CaseStatus.INVESTIGATING})
    return {"case": case}


def route_to_specialist(state: CaseState) -> str:
    category = state["case"].category
    if category not in _SPECIALISTS:
        return "unknown_category"
    return category.value


def investigate(state: CaseState) -> CaseState:
    case = state["case"]
    specialist = _SPECIALISTS[case.category]
    raw_proposal = specialist(case)
    proposal = resolution_planner(raw_proposal)
    return {"proposal": proposal, "case": case.model_copy(update={"status": CaseStatus.PROPOSED})}


def unknown_category(state: CaseState) -> CaseState:
    case = state["case"]
    proposal = ProposedAction(
        case_id=case.case_id, action="escalate",
        rationale="No specialist is scoped for this exception category; failing closed.",
        evidence_refs=[], confidence=0.0, risk_tier=case.default_tier, proposed_by="coordinator",
    )
    return {"proposal": proposal, "case": case.model_copy(update={"status": CaseStatus.PROPOSED})}


def apply_policy(state: CaseState) -> CaseState:
    result = policy_gate(state["case"], state["proposal"])
    if result.decision == "deny":
        status = CaseStatus.POLICY_DENIED
    elif result.decision == "auto":
        status = CaseStatus.AUTHORIZED
    else:
        status = CaseStatus.APPROVAL_PENDING
    return {"policy_result": result, "case": state["case"].model_copy(update={"status": status})}


def route_after_policy(state: CaseState) -> Literal["denied", "auto", "approval"]:
    decision = state["policy_result"].decision
    if decision == "deny":
        return "denied"
    if decision == "auto":
        return "auto"
    return "approval"


def denied(state: CaseState) -> CaseState:
    case = state["case"].model_copy(update={"status": CaseStatus.CLOSED})
    return {"case": case}


def human_approval(state: CaseState) -> CaseState:
    case, proposal, policy_result = state["case"], state["proposal"], state["policy_result"]
    decision = interrupt({
        "case_id": case.case_id,
        "return_code": case.return_code,
        "proposed_action": proposal.action,
        "rationale": proposal.rationale,
        "evidence_refs": proposal.evidence_refs,
        "confidence": proposal.confidence,
        "policy_reason": policy_result.reason,
    })
    approval = ApprovalRecord(
        case_id=case.case_id, action_digest=action_digest(proposal),
        approver="cli_operator", decision=decision, timestamp="",
    )
    status = CaseStatus.AUTHORIZED if decision == "approve" else CaseStatus.REJECTED
    return {"approval": approval, "case": case.model_copy(update={"status": status})}


def route_after_approval(state: CaseState) -> Literal["authorized", "rejected"]:
    return "authorized" if state["case"].status == CaseStatus.AUTHORIZED else "rejected"


def rejected(state: CaseState) -> CaseState:
    case = state["case"].model_copy(update={"status": CaseStatus.CLOSED})
    return {"case": case}


def execute_node(state: CaseState) -> CaseState:
    case, proposal = state["case"], state["proposal"]
    idempotency_key = action_digest(proposal)
    command = issue_command(case.case_id, proposal.action, idempotency_key)
    command = execute_command(command["command_id"])
    return {"command": command, "case": case.model_copy(update={"status": CaseStatus.EXECUTED})}


def verify_node(state: CaseState) -> CaseState:
    # Independent of the node that executed the command -- re-reads the
    # ledger from disk rather than trusting state["command"] as-is.
    verified = verify_command(state["command"]["command_id"])
    status = CaseStatus.VERIFIED if verified["verification"]["verified"] else CaseStatus.CLOSED
    case = state["case"].model_copy(update={"status": status})
    return {"command": verified, "case": case}


def build_graph():
    graph = StateGraph(CaseState)
    graph.add_node("triage", triage)
    graph.add_node("account_identity", investigate)
    graph.add_node("funds_timing", investigate)
    graph.add_node("authorization_compliance", investigate)
    graph.add_node("unknown_category", unknown_category)
    graph.add_node("policy_gate", apply_policy)
    graph.add_node("denied", denied)
    graph.add_node("human_approval", human_approval)
    graph.add_node("rejected", rejected)
    graph.add_node("execute", execute_node)
    graph.add_node("verify", verify_node)

    graph.set_entry_point("triage")
    graph.add_conditional_edges("triage", route_to_specialist, {
        "account_identity": "account_identity",
        "funds_timing": "funds_timing",
        "authorization_compliance": "authorization_compliance",
        "unknown_category": "unknown_category",
    })
    for node in ("account_identity", "funds_timing", "authorization_compliance", "unknown_category"):
        graph.add_edge(node, "policy_gate")

    graph.add_conditional_edges("policy_gate", route_after_policy, {
        "denied": "denied", "auto": "execute", "approval": "human_approval",
    })
    graph.add_conditional_edges("human_approval", route_after_approval, {
        "authorized": "execute", "rejected": "rejected",
    })
    graph.add_edge("execute", "verify")
    graph.add_edge("denied", END)
    graph.add_edge("rejected", END)
    graph.add_edge("verify", END)
    return graph
