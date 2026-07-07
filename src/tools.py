"""Read-only mock tools backing the specialist investigator agents. There
are deliberately no write/posting functions in this module -- least agency
is enforced by omission, not by prompt instruction."""

import json
from pathlib import Path

from langchain_core.tools import tool

DATA_DIR = Path(__file__).parent.parent / "data"
_CUSTOMER_MASTER = json.loads((DATA_DIR / "customer_master.json").read_text())
_ROUTING_DIRECTORY = json.loads((DATA_DIR / "routing_directory.json").read_text())


@tool
def get_customer_record(customer_id: str) -> dict:
    """Look up the read-only core-banking customer/account record for a customer_id.
    Returns account_status, kyc_verified, and any disputed_transactions on file.
    Returns {"found": False} if no record exists -- this is itself evidence,
    not an error to work around."""
    record = _CUSTOMER_MASTER.get(customer_id)
    if record is None:
        return {"found": False, "customer_id": customer_id}
    return {"found": True, "customer_id": customer_id, **record}


@tool
def get_routing_participant(routing_number: str) -> dict:
    """Look up the read-only Fed routing-participant directory entry for a
    routing_number. Confirms whether the RTN is an active participant --
    it cannot confirm or infer a customer's account number."""
    entry = _ROUTING_DIRECTORY.get(routing_number)
    if entry is None:
        return {"found": False, "routing_number": routing_number}
    return {"found": True, "routing_number": routing_number, **entry}


@tool
def get_balance_snapshot(customer_id: str) -> dict:
    """Look up the read-only available-balance snapshot for a customer_id
    at time of investigation. Does not initiate any debit, credit, or retry."""
    record = _CUSTOMER_MASTER.get(customer_id)
    if record is None or "available_balance_cents" not in record:
        return {"found": False, "customer_id": customer_id}
    return {"found": True, "customer_id": customer_id, "available_balance_cents": record["available_balance_cents"]}
