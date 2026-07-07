"""Fabricates synthetic ACH batch data for the reconciliation prototype.

Generates a fixed (not random) dataset so every demo run is reproducible:
- ach_originated.csv: the outbound ACH batch as originated by the bank.
- ach_returns.csv: the subset of trace_ids that came back with a return code.
- customer_master.json: mock read-only "core banking" customer/account records.
- routing_directory.json: mock read-only Fed routing-participant directory.

Run directly: python data/generate_dummy_data.py
"""

import csv
import json
from pathlib import Path

DATA_DIR = Path(__file__).parent

ORIGINATED = [
    # trace_id, customer_id, account_last4, routing_number, amount_cents, currency, effective_date, direction
    ("TR1001", "CUST001", "4471", "021000021", 125000, "USD", "2026-07-01", "debit"),
    ("TR1002", "CUST002", "8830", "021000021", 45000, "USD", "2026-07-01", "debit"),
    ("TR1003", "CUST003", "1120", "011401533", 980000, "USD", "2026-07-01", "credit"),
    ("TR1004", "CUST004", "5567", "021000021", 32000, "USD", "2026-07-01", "debit"),
    ("TR1005", "CUST005", "9012", "121000248", 27500, "USD", "2026-07-02", "debit"),
    ("TR1006", "CUST006", "3345", "021000021", 610000, "USD", "2026-07-02", "credit"),
    ("TR1007", "CUST007", "7788", "011401533", 15000, "USD", "2026-07-02", "debit"),
    ("TR1008", "CUST008", "2234", "121000248", 89000, "USD", "2026-07-02", "debit"),
    ("TR1009", "CUST009", "6650", "021000021", 210000, "USD", "2026-07-03", "credit"),
    ("TR1010", "CUST010", "4409", "011401533", 500000, "USD", "2026-07-03", "debit"),
    ("TR1011", "CUST011", "8821", "021000021", 18000, "USD", "2026-07-03", "debit"),
    ("TR1012", "CUST012", "1156", "121000248", 62000, "USD", "2026-07-03", "debit"),
    ("TR1013", "CUST013", "3390", "021000021", 340000, "USD", "2026-07-04", "credit"),
    ("TR1014", "CUST014", "7712", "011401533", 41000, "USD", "2026-07-04", "debit"),
    ("TR1015", "CUST015", "2298", "021000021", 9500, "USD", "2026-07-04", "debit"),
    ("TR1016", "CUST016", "6634", "121000248", 175000, "USD", "2026-07-05", "credit"),
    ("TR1017", "CUST017", "4423", "021000021", 53000, "USD", "2026-07-05", "debit"),
    ("TR1018", "CUST018", "8845", "011401533", 22000, "USD", "2026-07-05", "debit"),
    ("TR1019", "CUST019", "1167", "021000021", 310000, "USD", "2026-07-05", "credit"),
    ("TR1020", "CUST020", "3378", "121000248", 47500, "USD", "2026-07-06", "debit"),
    ("TR1021", "CUST021", "7723", "021000021", 128000, "USD", "2026-07-06", "debit"),
    ("TR1022", "CUST022", "2245", "011401533", 66000, "USD", "2026-07-06", "debit"),
    ("TR1023", "CUST023", "6689", "021000021", 890000, "USD", "2026-07-06", "credit"),
    ("TR1024", "CUST024", "4456", "121000248", 19500, "USD", "2026-07-07", "debit"),
    ("TR1025", "CUST025", "8867", "021000021", 275000, "USD", "2026-07-07", "debit"),
]

# One return per exception case, spanning funds/timing, account/identity, and
# authorization/compliance categories (see taxonomy.py for code -> category mapping).
RETURNS = [
    ("TR1002", "R01", "2026-07-03"),   # insufficient funds
    ("TR1004", "R09", "2026-07-04"),   # uncollected funds
    ("TR1007", "R03", "2026-07-04"),   # no account / unable to locate account
    ("TR1010", "R04", "2026-07-05"),   # invalid account number structure
    ("TR1012", "R05", "2026-07-05"),   # unauthorized debit to consumer account
    ("TR1014", "R07", "2026-07-06"),   # authorization revoked
    ("TR1018", "R10", "2026-07-07"),   # customer advises not authorized
    ("TR1022", "R29", "2026-07-08"),   # corporate customer advises not authorized
]

# Read-only "core banking" mock records, keyed by customer_id. Deliberately
# includes cases that support or refute a proposed fix (e.g. CUST007 has no
# matching account on file at all, matching its R03 return).
CUSTOMER_MASTER = {
    "CUST002": {"name": "J. Alvarez", "account_last4": "8830", "account_status": "active", "available_balance_cents": 12000, "kyc_verified": True},
    "CUST004": {"name": "P. Nguyen", "account_last4": "5567", "account_status": "active", "available_balance_cents": 8000, "kyc_verified": True},
    "CUST007": {"name": "no matching customer record", "account_last4": None, "account_status": "not_found", "available_balance_cents": None, "kyc_verified": False},
    "CUST010": {"name": "R. Whitfield", "account_last4": "4491", "account_status": "active", "available_balance_cents": 950000, "kyc_verified": True},
    "CUST012": {"name": "S. Okafor", "account_last4": "1156", "account_status": "active", "available_balance_cents": 62000, "kyc_verified": True, "disputed_transactions": ["TR1012"]},
    "CUST014": {"name": "M. Delgado", "account_last4": "7712", "account_status": "closed", "available_balance_cents": 0, "kyc_verified": True, "authorization_revoked_date": "2026-06-20"},
    "CUST018": {"name": "A. Petrov", "account_last4": "8845", "account_status": "active", "available_balance_cents": 41000, "kyc_verified": True, "disputed_transactions": ["TR1018"]},
    "CUST022": {"name": "Meridian Supply Co.", "account_last4": "2245", "account_status": "active", "available_balance_cents": 220000, "kyc_verified": True, "disputed_transactions": ["TR1022"]},
}

ROUTING_DIRECTORY = {
    "021000021": {"participant_name": "JPMorgan Chase", "active": True, "rtn_check_digit_valid": True},
    "011401533": {"participant_name": "People's United Bank", "active": True, "rtn_check_digit_valid": True},
    "121000248": {"participant_name": "Wells Fargo", "active": True, "rtn_check_digit_valid": True},
}


def write_csv(path, header, rows):
    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def main():
    write_csv(
        DATA_DIR / "ach_originated.csv",
        ["trace_id", "customer_id", "account_last4", "routing_number", "amount_cents", "currency", "effective_date", "direction"],
        ORIGINATED,
    )
    write_csv(
        DATA_DIR / "ach_returns.csv",
        ["trace_id", "return_code", "return_date"],
        RETURNS,
    )
    (DATA_DIR / "customer_master.json").write_text(json.dumps(CUSTOMER_MASTER, indent=2))
    (DATA_DIR / "routing_directory.json").write_text(json.dumps(ROUTING_DIRECTORY, indent=2))
    print(f"Wrote {len(ORIGINATED)} originated records, {len(RETURNS)} returns, "
          f"{len(CUSTOMER_MASTER)} customer records, {len(ROUTING_DIRECTORY)} routing entries to {DATA_DIR}")


if __name__ == "__main__":
    main()
