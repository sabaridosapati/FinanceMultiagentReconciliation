"""Correlates originated transactions with returns into transaction-level
ExceptionCases (case isolation, not batch-wide blast radius)."""

from src.schemas import ExceptionCase, TransactionRecord
from src.taxonomy import lookup


def build_cases(transactions: dict[str, TransactionRecord], returns: list[dict]) -> list[ExceptionCase]:
    cases = []
    for ret in returns:
        trace_id = ret["trace_id"]
        transaction = transactions.get(trace_id)
        if transaction is None:
            # A return referencing a trace_id we never originated is itself
            # an integrity exception; skip rather than fabricate a case.
            continue
        taxonomy_entry = lookup(ret["return_code"])
        cases.append(
            ExceptionCase(
                case_id=f"CASE-{trace_id}",
                trace_id=trace_id,
                return_code=ret["return_code"],
                return_date=ret["return_date"],
                category=taxonomy_entry["category"],
                default_tier=taxonomy_entry["default_tier"],
                transaction=transaction,
            )
        )
    return cases
