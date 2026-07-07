"""Exact, versioned ACH return-code taxonomy. Lookup only -- never inferred
by an LLM. R03/R04 are account exceptions, not routing exceptions (the
domain correction from the architecture report: a routing directory can
confirm whether an RTN participates, but cannot validate a customer's
account number)."""

from src.schemas import Category, RiskTier

TAXONOMY_VERSION = "2026-07-05.v1"

TAXONOMY = {
    "R01": {"description": "Insufficient Funds", "category": Category.FUNDS_TIMING, "default_tier": RiskTier.B},
    "R09": {"description": "Uncollected Funds", "category": Category.FUNDS_TIMING, "default_tier": RiskTier.B},
    "R03": {"description": "No Account/Unable to Locate Account", "category": Category.ACCOUNT_IDENTITY, "default_tier": RiskTier.C},
    "R04": {"description": "Invalid Account Number Structure", "category": Category.ACCOUNT_IDENTITY, "default_tier": RiskTier.C},
    "R05": {"description": "Unauthorized Debit to Consumer Account", "category": Category.AUTHORIZATION_COMPLIANCE, "default_tier": RiskTier.D},
    "R07": {"description": "Authorization Revoked by Customer", "category": Category.AUTHORIZATION_COMPLIANCE, "default_tier": RiskTier.D},
    "R10": {"description": "Customer Advises Not Authorized", "category": Category.AUTHORIZATION_COMPLIANCE, "default_tier": RiskTier.D},
    "R29": {"description": "Corporate Customer Advises Not Authorized", "category": Category.AUTHORIZATION_COMPLIANCE, "default_tier": RiskTier.D},
}

# Tier D can never be auto-resolved or approved away, regardless of any
# agent's confidence -- enforced deterministically in policy.py, not left
# to prompt instructions.
PROHIBITED_TIERS = {RiskTier.D}


def lookup(return_code: str) -> dict:
    entry = TAXONOMY.get(return_code)
    if entry is None:
        # Unknown code: fail closed rather than guess.
        return {"description": "Unknown return code", "category": Category.UNKNOWN, "default_tier": RiskTier.D}
    return entry
