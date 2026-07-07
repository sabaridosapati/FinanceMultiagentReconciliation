"""Deterministic policy/constraint gate. This is the only component that
turns a proposal into an authorization decision -- the agent that proposed
the action never approves its own proposal (segregation of duties)."""

from src.schemas import ExceptionCase, PolicyResult, ProposedAction, RiskTier
from src.taxonomy import PROHIBITED_TIERS

CONFIDENCE_THRESHOLD = 0.6


def policy_gate(case: ExceptionCase, proposal: ProposedAction) -> PolicyResult:
    # Tier D is decided by the taxonomy, not by the agent's proposal or
    # confidence. Fail closed: always deny/escalate, no exceptions.
    if case.default_tier in PROHIBITED_TIERS:
        return PolicyResult(
            case_id=case.case_id,
            tier=RiskTier.D,
            decision="deny",
            reason=f"Return code {case.return_code} is a prohibited category ({case.category.value}); "
                   f"mandatory escalation regardless of any proposed action.",
        )

    tier = proposal.risk_tier
    if tier == RiskTier.B and proposal.confidence < CONFIDENCE_THRESHOLD:
        tier = RiskTier.C  # low confidence forfeits one-click eligibility

    if tier == RiskTier.A:
        return PolicyResult(case_id=case.case_id, tier=tier, decision="auto",
                             reason="Deterministic tier A case, no monetary impact, auto-processed.")
    if tier == RiskTier.B:
        return PolicyResult(case_id=case.case_id, tier=tier, decision="needs_approval",
                             reason=f"High-confidence recommendation (confidence={proposal.confidence:.2f}); one-click approval required.")
    return PolicyResult(case_id=case.case_id, tier=RiskTier.C, decision="needs_approval",
                         reason="Ambiguous or low-confidence case; full human review required.")
