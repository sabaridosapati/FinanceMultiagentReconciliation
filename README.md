# Multi-Agent Payment Reconciliation (Prototype)

A working, small-scale prototype of a multi-agent ACH exception-reconciliation
pipeline. It follows the architecture recommended in
`../payment_reconciliation_report_work/build_report.py` (a review of an
earlier flawed 4-agent LangGraph design), scaled down to a local demo running
on synthetic data. See `plan.md` for the full design writeup, `memory.md` for
a running decision log, and `docs/Implementation_Report.docx` for a
diagrammed implementation walkthrough.

**This is a learning/demo prototype, not a production system.** All data is
fabricated, and "posting"/"execution" is simulated in a local JSON file
standing in for a core banking ledger.

## Architecture

Deterministic code does everything that must be exact (parsing, return-code
taxonomy, policy, posting). Bounded LLM agents are invoked **only** for the
residual ambiguous exceptions, as read-only investigators — they propose a
resolution, they never execute one.

```
generate dummy data
        |
        v
   parse (CSV) -> correlate -> taxonomy lookup     [deterministic]
        |
        v
   triage: route by exception category             [deterministic]
        |
        +--> account_identity_investigator (R03/R04)      [bounded LLM, read-only]
        +--> funds_timing_investigator (R01/R09)           [bounded LLM, read-only]
        +--> authorization_compliance_investigator          [bounded LLM, read-only,
             (R05/R07/R10/R29)                               output constrained to
                                                              escalate/deny only]
        |
        v
   resolution_planner (pass-through in this prototype)     [deterministic]
        |
        v
   policy_gate: risk tier A/B/C/D                          [deterministic]
        |
        +--> tier D -> always denied, no approval possible
        +--> tier A -> auto-execute
        +--> tier B/C -> human_approval (LangGraph interrupt: CLI y/n or Streamlit buttons)
        |
        v
   execute (issue_command + idempotency key)               [deterministic]
        |
        v
   verify (independent re-read of the ledger)               [deterministic]
        |
        v
   report.py: batch summary + per-case audit trail
```

### Return-code taxonomy (`src/taxonomy.py`)

| Code | Meaning | Category | Tier |
|------|---------|----------|------|
| R01  | Insufficient Funds | funds_timing | B |
| R09  | Uncollected Funds | funds_timing | B |
| R03  | No Account/Unable to Locate Account | account_identity | C |
| R04  | Invalid Account Number Structure | account_identity | C |
| R05  | Unauthorized Debit to Consumer Account | authorization_compliance | D |
| R07  | Authorization Revoked | authorization_compliance | D |
| R10  | Customer Advises Not Authorized | authorization_compliance | D |
| R29  | Corporate Customer Advises Not Authorized | authorization_compliance | D |

R03/R04 are deliberately account exceptions, not routing exceptions (a
correction from the source architecture report). Tier D is hardcoded to
always deny/escalate in `policy.py`, regardless of what any agent proposes.

## Setup

1. Activate the existing venv:
   ```
   paymentrecon\Scripts\activate
   ```
2. Install dependencies (if you hit `CERTIFICATE_VERIFY_FAILED` behind a
   corporate/SSL-inspecting proxy, pass `--cert path\to\combined_ca_bundle.pem`,
   e.g. the one in `..\DataRAG\data\combined_ca_bundle.pem`):
   ```
   pip install -r requirements.txt
   ```
3. Configure your API key: copy `.env.example` to `.env` and fill in
   `GEMINI_API_KEY` (get one at Google AI Studio). If you're behind an
   SSL-inspecting proxy, also uncomment and set the `SSL_CERT_FILE` /
   `REQUESTS_CA_BUNDLE` / `GRPC_DEFAULT_SSL_ROOTS_FILE_PATH` lines.

## Usage

### Command line

```
python run.py
```

This generates the dummy ACH batch (if not already present), runs all 8
exception cases through the graph, prompts `Approve? [y/n]` at the CLI for
any tier B/C case, and prints a final batch summary plus a per-case audit
trail (also saved to `data/audit_trail.json`). `data/ledger.json` is reset
each run and shows the simulated command/execution/verification trail.

### Streamlit UI

```
streamlit run app.py
```

Same graph, browser UI instead of console prompts (`http://localhost:8501`).
Tier B/C cases show an Approve/Reject panel with the proposed action,
confidence, rationale, evidence, and policy reason; tier D cases resolve to
`CLOSED` with no prompt at all, by design. The sidebar's "Restart batch"
button resets the ledger and re-runs the batch from case 1.

> Gemini's free tier allows 20 requests/day per model, and each specialist
> call uses 2 requests -- repeated test runs can exhaust the daily quota
> partway through the 8-case batch. This shows up as a `429
> RESOURCE_EXHAUSTED` error, not a bug in the app.

## Files

- `data/generate_dummy_data.py` — fabricates `ach_originated.csv`,
  `ach_returns.csv`, `customer_master.json`, `routing_directory.json`.
- `src/schemas.py` — Pydantic models shared across the pipeline.
- `src/taxonomy.py` — exact ACH return-code lookup table.
- `src/parsing.py` / `src/correlate.py` — deterministic parse + case
  correlation, no LLM involved.
- `src/policy.py` — deterministic risk-tier policy gate.
- `src/tools.py` — read-only mock tools backing the specialist agents.
- `src/agents.py` — bounded Gemini-backed specialist investigators.
- `src/graph.py` — LangGraph `StateGraph` wiring the full pipeline.
- `src/execution.py` — simulated command ledger, idempotency, verifier.
- `src/report.py` — shared audit-trail/summary builders used by both entry points.
- `run.py` — CLI entry point.
- `app.py` — Streamlit UI entry point (same graph, browser-based approval).
- `docs/generate_diagram.py` / `docs/build_report.py` — generate the
  architecture diagram and `docs/Implementation_Report.docx`.
- `plan.md` — original design document (context, scope decisions, file layout).
- `memory.md` — running log of decisions and issues encountered since `plan.md`.

## Known limitations

- The `MemorySaver` checkpointer logs a `Deserializing unregistered type`
  warning for the custom Pydantic/enum types in graph state. It's non-fatal —
  this prototype only needs in-run checkpointing to support the interrupt/resume
  approval flow, not durable cross-restart recovery — but a production
  checkpointer would need these types registered explicitly.
- Gemini's free tier is capped at 20 requests/day per model; each specialist
  call uses 2 requests (one tool-call turn, one structured-output turn), so
  repeated full-batch runs can hit `429 RESOURCE_EXHAUSTED` before finishing.
- Execution/posting is a local JSON ledger (`data/ledger.json`), not a real
  core-banking system — see `docs/Implementation_Report.docx` section 6 for
  the full list of prototype-vs-production gaps.
