"""Typed state for the reconciliation pipeline. Pydantic models are the
contract between deterministic code and LLM agents: agents fill in
ProposedAction, everything else is produced or validated by plain code."""

from enum import Enum

from pydantic import BaseModel, Field


class Category(str, Enum):
    FUNDS_TIMING = "funds_timing"
    ACCOUNT_IDENTITY = "account_identity"
    AUTHORIZATION_COMPLIANCE = "authorization_compliance"
    UNKNOWN = "unknown"


class RiskTier(str, Enum):
    A = "A"  # deterministic, no monetary impact -> auto
    B = "B"  # high-confidence recommendation -> one-click approval
    C = "C"  # ambiguous -> full human review
    D = "D"  # prohibited -> always escalate/deny, never autonomous


class CaseStatus(str, Enum):
    OPEN = "OPEN"
    INVESTIGATING = "INVESTIGATING"
    PROPOSED = "PROPOSED"
    POLICY_DENIED = "POLICY_DENIED"
    APPROVAL_PENDING = "APPROVAL_PENDING"
    AUTHORIZED = "AUTHORIZED"
    REJECTED = "REJECTED"
    EXECUTED = "EXECUTED"
    VERIFIED = "VERIFIED"
    CLOSED = "CLOSED"


class TransactionRecord(BaseModel):
    trace_id: str
    customer_id: str
    account_last4: str
    routing_number: str
    amount_cents: int
    currency: str
    effective_date: str
    direction: str


class ExceptionCase(BaseModel):
    case_id: str
    trace_id: str
    return_code: str
    return_date: str
    category: Category
    default_tier: RiskTier
    status: CaseStatus = CaseStatus.OPEN
    transaction: TransactionRecord


class ProposedAction(BaseModel):
    case_id: str
    action: str  # retry | return_to_customer | request_correction | escalate | deny
    rationale: str
    evidence_refs: list[str]
    confidence: float = Field(ge=0.0, le=1.0)
    risk_tier: RiskTier
    proposed_by: str


class PolicyResult(BaseModel):
    case_id: str
    tier: RiskTier
    decision: str  # auto | needs_approval | deny
    reason: str


class ApprovalRecord(BaseModel):
    case_id: str
    action_digest: str
    approver: str
    decision: str  # approve | reject
    timestamp: str
