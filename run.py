"""CLI entry point: runs the reconciliation graph over the dummy ACH batch,
prompting for human approval at the CLI when a case reaches that gate."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv

load_dotenv()

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from src.correlate import build_cases
from src.execution import LEDGER_PATH
from src.graph import build_graph
from src.parsing import load_returns, load_transactions
from src.report import print_and_save_report

DATA_DIR = Path(__file__).parent / "data"


def run_case(app, case):
    config = {"configurable": {"thread_id": case.case_id}}
    result = app.invoke({"case": case}, config=config)
    while "__interrupt__" in result:
        payload = result["__interrupt__"][0].value
        print(f"\n--- Approval required: {payload['case_id']} ({payload['return_code']}) ---")
        print(f"  Proposed action: {payload['proposed_action']}  (confidence={payload['confidence']:.2f})")
        print(f"  Rationale: {payload['rationale']}")
        print(f"  Evidence: {payload['evidence_refs']}")
        print(f"  Policy: {payload['policy_reason']}")
        answer = input("  Approve? [y/n]: ").strip().lower()
        decision = "approve" if answer == "y" else "reject"
        result = app.invoke(Command(resume=decision), config=config)
    return result


def main():
    if not (DATA_DIR / "ach_originated.csv").exists():
        from data.generate_dummy_data import main as generate_dummy_data
        generate_dummy_data()
    if LEDGER_PATH.exists():
        LEDGER_PATH.unlink()  # start each run from a clean ledger

    transactions = load_transactions(DATA_DIR / "ach_originated.csv")
    returns = load_returns(DATA_DIR / "ach_returns.csv")
    cases = build_cases(transactions, returns)

    graph = build_graph().compile(checkpointer=MemorySaver())

    final_states = []
    for case in cases:
        print(f"\n=== Processing {case.case_id} ({case.return_code}) ===")
        result = run_case(graph, case)
        final_states.append(result)

    print_and_save_report(final_states)


if __name__ == "__main__":
    main()
