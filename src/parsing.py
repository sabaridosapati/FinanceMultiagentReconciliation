"""Deterministic parsing of the ACH batch and returns files. This module
never calls an LLM: parsing and record completeness are authoritative code,
not agent judgment (per the architecture report's P0 finding on the
original design)."""

import csv
from pathlib import Path

from src.schemas import TransactionRecord


def load_transactions(path: Path) -> dict[str, TransactionRecord]:
    records: dict[str, TransactionRecord] = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            record = TransactionRecord(
                trace_id=row["trace_id"],
                customer_id=row["customer_id"],
                account_last4=row["account_last4"],
                routing_number=row["routing_number"],
                amount_cents=int(row["amount_cents"]),
                currency=row["currency"],
                effective_date=row["effective_date"],
                direction=row["direction"],
            )
            records[record.trace_id] = record
    return records


def load_returns(path: Path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))
