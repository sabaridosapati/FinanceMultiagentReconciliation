"""Bounded LLM specialist investigators. Each specialist gets exactly one
read-only tool -- least agency by construction, not by prompt instruction.
Specialists never see a write/posting tool because none exists in
src/tools.py. Every proposal must carry evidence_refs citing the tool
result it read (evidence before explanation)."""

import json
import os

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field

from src.schemas import ExceptionCase, ProposedAction
from src.tools import get_balance_snapshot, get_customer_record

_model_cache: ChatGoogleGenerativeAI | None = None


def get_model() -> ChatGoogleGenerativeAI:
    global _model_cache
    if _model_cache is None:
        _model_cache = ChatGoogleGenerativeAI(
            model=os.environ.get("GEMINI_CHAT_MODEL", "gemini-2.5-flash"),
            google_api_key=os.environ["GEMINI_API_KEY"],
            temperature=0,
        )
    return _model_cache


class SpecialistOutput(BaseModel):
    action: str = Field(description="One of: retry, return_to_customer, request_correction, escalate, deny")
    rationale: str = Field(description="Why this action follows from the evidence, citing what the tool returned")
    confidence: float = Field(ge=0.0, le=1.0)


def _run_specialist(case: ExceptionCase, tool_fn, specialist_name: str, system_prompt: str,
                     allowed_actions: set[str] | None = None) -> ProposedAction:
    model = get_model()
    user_msg = (
        f"Case {case.case_id}: ACH return code {case.return_code} for customer_id "
        f"{case.transaction.customer_id}, trace {case.trace_id}, amount {case.transaction.amount_cents} "
        f"cents, direction {case.transaction.direction}. Use your tool to investigate before proposing anything."
    )

    tool_call_msg = model.bind_tools([tool_fn]).invoke(
        [SystemMessage(system_prompt), HumanMessage(user_msg)]
    )

    evidence_refs = []
    evidence_text = ""
    for tc in tool_call_msg.tool_calls:
        result = tool_fn.invoke(tc["args"])
        evidence_refs.append(f"{tool_fn.name}({tc['args']}) -> {json.dumps(result)}")
        evidence_text += f"\nTool result from {tool_fn.name}: {json.dumps(result)}"

    if not evidence_refs:
        # The model must ground every proposal in tool evidence. If it
        # didn't call the tool, fail closed rather than let it guess.
        return ProposedAction(
            case_id=case.case_id, action="escalate",
            rationale="Specialist did not call its read-only tool; no evidence to ground a proposal.",
            evidence_refs=[], confidence=0.0, risk_tier=case.default_tier, proposed_by=specialist_name,
        )

    structured_model = model.with_structured_output(SpecialistOutput)
    proposal_prompt = f"{user_msg}\n{evidence_text}\n\nBased only on this evidence, propose a resolution."
    result = structured_model.invoke([SystemMessage(system_prompt), HumanMessage(proposal_prompt)])

    action = result.action
    if allowed_actions is not None and action not in allowed_actions:
        # Fail closed: this specialist's output space is restricted at the
        # code layer, not left to the prompt.
        action = "escalate"

    return ProposedAction(
        case_id=case.case_id, action=action, rationale=result.rationale,
        evidence_refs=evidence_refs, confidence=result.confidence,
        risk_tier=case.default_tier, proposed_by=specialist_name,
    )


def account_identity_investigator(case: ExceptionCase) -> ProposedAction:
    system_prompt = (
        "You are a bounded ACH account/identity exception investigator. R03 means "
        "No Account/Unable to Locate Account; R04 means Invalid Account Number Structure. "
        "These are ACCOUNT exceptions, not routing exceptions. You may look up the customer's "
        "core-banking record. You must NEVER invent or infer a corrected account number -- "
        "if the record doesn't resolve the exception, propose request_correction or escalate."
    )
    return _run_specialist(case, get_customer_record, "account_identity_investigator", system_prompt)


def funds_timing_investigator(case: ExceptionCase) -> ProposedAction:
    system_prompt = (
        "You are a bounded ACH funds/timing exception investigator (R01 insufficient funds, "
        "R09 uncollected funds). You may look up the customer's available-balance snapshot. "
        "You cannot initiate a debit or retry yourself -- you only propose retry, "
        "return_to_customer, or escalate."
    )
    return _run_specialist(case, get_balance_snapshot, "funds_timing_investigator", system_prompt)


def authorization_compliance_investigator(case: ExceptionCase) -> ProposedAction:
    system_prompt = (
        "You are a bounded ACH authorization/compliance exception investigator (R05 unauthorized "
        "debit, R07 authorization revoked, R10/R29 customer advises not authorized). These are "
        "restricted categories. You may look up the customer's core-banking record for context "
        "(e.g. disputed_transactions, authorization_revoked_date). Your ONLY allowed proposals are "
        "escalate or deny -- you must never propose retry, return_to_customer, or request_correction "
        "for this category, regardless of how clear the evidence looks."
    )
    return _run_specialist(
        case, get_customer_record, "authorization_compliance_investigator", system_prompt,
        allowed_actions={"escalate", "deny"},
    )


def resolution_planner(proposal: ProposedAction) -> ProposedAction:
    """Deterministic pass-through in this prototype: with one specialist per
    case there is nothing to synthesize across multiple investigators. Kept
    as a distinct step so specialist-evidence vs. final-proposal remains a
    visible seam (per report 6.3), without adding a needless LLM call
    ("avoid agent theater")."""
    return proposal
