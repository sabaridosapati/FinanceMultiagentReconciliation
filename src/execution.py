"""Simulated execution gateway: a dummy JSON ledger stands in for the core
ledger/GL. The shape is real even though the backend is a stub -- one
command per action, an idempotency key, and a verification step that is a
separate function/call site from whatever proposed or authorized the
action (independent verification)."""

import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from src.schemas import ProposedAction

LEDGER_PATH = Path(__file__).parent.parent / "data" / "ledger.json"


def action_digest(proposal: ProposedAction) -> str:
    payload = f"{proposal.case_id}|{proposal.action}|{proposal.risk_tier}"
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def _load_ledger() -> list[dict]:
    if not LEDGER_PATH.exists():
        return []
    return json.loads(LEDGER_PATH.read_text())


def _save_ledger(entries: list[dict]) -> None:
    LEDGER_PATH.write_text(json.dumps(entries, indent=2))


def issue_command(case_id: str, action: str, idempotency_key: str) -> dict:
    """Creates one immutable command per action. Re-issuing with the same
    idempotency_key returns the original command rather than creating a
    duplicate financial effect."""
    ledger = _load_ledger()
    existing = next((e for e in ledger if e["idempotency_key"] == idempotency_key), None)
    if existing is not None:
        return existing
    command = {
        "command_id": f"CMD-{uuid.uuid4().hex[:8]}",
        "case_id": case_id,
        "action": action,
        "idempotency_key": idempotency_key,
        "status": "issued",
        "issued_at": datetime.now(timezone.utc).isoformat(),
        "receipt": None,
        "verification": None,
    }
    ledger.append(command)
    _save_ledger(ledger)
    return command


def execute(command_id: str) -> dict:
    """Simulates calling the external adapter and capturing a receipt."""
    ledger = _load_ledger()
    for entry in ledger:
        if entry["command_id"] == command_id:
            if entry["status"] == "issued":
                entry["status"] = "executed"
                entry["receipt"] = {
                    "provider_receipt_id": f"RCPT-{uuid.uuid4().hex[:8]}",
                    "executed_at": datetime.now(timezone.utc).isoformat(),
                }
            _save_ledger(ledger)
            return entry
    raise KeyError(f"Unknown command_id {command_id}")


def verify(command_id: str) -> dict:
    """Independently re-reads the ledger from disk and proves the
    post-condition -- deliberately not fed the in-memory command object
    from the caller that executed it."""
    ledger = _load_ledger()
    for entry in ledger:
        if entry["command_id"] == command_id:
            verified = entry["status"] == "executed" and entry["receipt"] is not None
            entry["verification"] = {
                "verified": verified,
                "verified_at": datetime.now(timezone.utc).isoformat(),
            }
            entry["status"] = "verified" if verified else "verification_failed"
            _save_ledger(ledger)
            return entry
    raise KeyError(f"Unknown command_id {command_id}")
