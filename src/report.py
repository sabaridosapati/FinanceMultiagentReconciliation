"""Final batch summary and per-case audit trail."""

import json
from pathlib import Path

REPORT_PATH = Path(__file__).parent.parent / "data" / "audit_trail.json"


def build_audit_trail(final_states: list[dict]) -> list[dict]:
    audit_trail = []
    for state in final_states:
        case = state["case"]
        proposal = state.get("proposal")
        policy_result = state.get("policy_result")
        approval = state.get("approval")
        command = state.get("command")
        audit_trail.append({
            "case_id": case.case_id,
            "return_code": case.return_code,
            "category": case.category.value,
            "final_status": case.status.value,
            "specialist": proposal.proposed_by if proposal else None,
            "proposed_action": proposal.action if proposal else None,
            "proposal_confidence": proposal.confidence if proposal else None,
            "evidence_refs": proposal.evidence_refs if proposal else None,
            "policy_decision": policy_result.decision if policy_result else None,
            "policy_reason": policy_result.reason if policy_result else None,
            "approval_decision": approval.decision if approval else None,
            "command_id": command["command_id"] if command else None,
            "verification": command.get("verification") if command else None,
        })
    return audit_trail


def summarize_statuses(final_states: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for state in final_states:
        status = state["case"].status.value
        counts[status] = counts.get(status, 0) + 1
    return counts


def save_audit_trail(audit_trail: list[dict]) -> Path:
    REPORT_PATH.write_text(json.dumps(audit_trail, indent=2))
    return REPORT_PATH


def print_and_save_report(final_states: list[dict]) -> None:
    counts = summarize_statuses(final_states)
    audit_trail = build_audit_trail(final_states)

    print("\n=== Batch summary ===")
    for status, count in sorted(counts.items()):
        print(f"  {status}: {count}")

    print("\n=== Per-case audit trail ===")
    for entry in audit_trail:
        print(f"  {entry['case_id']} [{entry['return_code']}/{entry['category']}] "
              f"-> {entry['specialist']} proposed '{entry['proposed_action']}' "
              f"(confidence={entry['proposal_confidence']}) "
              f"-> policy: {entry['policy_decision']} -> final: {entry['final_status']}")

    path = save_audit_trail(audit_trail)
    print(f"\nFull audit trail written to {path}")
