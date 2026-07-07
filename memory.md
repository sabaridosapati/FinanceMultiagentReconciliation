# Project memory / running log

Context and decision log for the multi-agent payment reconciliation
prototype. See `plan.md` for the original design doc and `README.md` for
setup/usage. This file tracks what's happened since, so a future session
(or a different developer) can pick up without re-deriving context.

## Origin

Reviewed `../payment_reconciliation_report_work/build_report.py` (an
842-line python-docx script whose text content is a full architecture
report: "Multi-Agent Payment Reconciliation - Updated Architecture Report
v2.0"). That report critiqued an earlier flawed 4-agent LangGraph design
(wrong ACH R03/R04 taxonomy, approval-bypass bugs, LLM parsing authoritative
files, non-atomic financial side effects, float money math) and proposed a
corrected architecture: deterministic parsing/taxonomy/policy/posting, with
bounded LLM agents invoked only for residual ambiguous exceptions as
read-only investigators. That report targets a real production bank
rollout (20-30 weeks, compliance sign-off) -- this project is a **scaled-down
working prototype using synthetic data only**, same architectural shape,
without the enterprise governance overhead.

## Scope decisions made (and why)

- **Exception domain**: ACH returns only, codes R01/R03/R04/R05/R07/R09/R10/R29
  -- spans funds/timing, account/identity, and authorization/compliance
  categories. Chosen because the source report's most detailed domain
  example (R03/R04) is ACH-specific.
- **R03/R04 = account exceptions, not routing exceptions** -- domain
  correction carried over from the source report; encoded in
  `src/taxonomy.py`.
- **Orchestration**: LangGraph `StateGraph` (v1.2.7 installed), per the
  report's recommendation.
- **LLM provider**: Google Gemini via `langchain-google-genai` --
  the only provider with a configured key on this machine (sibling project
  `DataRAG` uses `GEMINI_API_KEY`; no OpenAI/Anthropic key exists anywhere
  in `c:\Projects`).
- **Execution/posting is fully simulated** (`data/ledger.json` stands in for
  a core ledger), but structured the same way the report requires: command
  ledger + idempotency key + a verification step independent of the agent
  that proposed the fix (`src/execution.py`).
- **HITL approval** uses LangGraph's `interrupt()` + `Command(resume=...)`
  with a CLI y/n prompt standing in for a real approver UI.
- **Conventions mirrored from `DataRAG`**: plain `requirements.txt` + venv
  (no poetry/uv), `src/` layout, `.env` for secrets/config.
- **Project location**: `c:\Projects\MultiagentPayment`. The `paymentrecon\`
  subfolder is a Python 3.11.9 venv (created by the user before this
  project started) -- code lives in the parent folder, not inside it.

## Build status (as of 2026-07-06)

All modules built and standalone-verified:
- Dummy data generator (`data/generate_dummy_data.py`) -- 25 originated
  transactions, 8 returns covering all 8 codes.
- `src/schemas.py`, `src/taxonomy.py` -- verified R03/R04 -> account_identity,
  R05/R07/R10/R29 -> tier D.
- `src/parsing.py`, `src/correlate.py` -- verified standalone via CLI run.
- `src/policy.py` -- verified tier D always denies even a fabricated
  0.99-confidence tier-A proposal.
- `src/tools.py` -- read-only mock tools over `customer_master.json` /
  `routing_directory.json`; deliberately no write/posting functions exist
  in this module.
- `src/execution.py` -- command ledger + idempotency + independent verifier.
- `src/agents.py` -- bounded Gemini-backed specialists written (tool-calling
  + structured output via `SpecialistOutput`); code complete but **blocked
  on a live test** (see Open issue below).
- `src/graph.py`, `run.py`, `src/report.py` -- full pipeline wired.
  **Verified mechanically end-to-end using stubbed specialists**
  (monkeypatched `_SPECIALISTS`): R01/R09/R03/R04 correctly hit the
  `human_approval` interrupt, get approved, execute, and verify. R05/R07/
  R10/R29 are auto-denied by the policy gate with **no approval prompt at
  all**, regardless of the stub's proposed action -- confirms the core
  safety property (tier D can never be bypassed by an agent's proposal).

## Resolved issue: invalid Gemini API key

The `GEMINI_API_KEY` copied from `DataRAG/.env` returned `400
API_KEY_INVALID` from Google -- confirmed via a direct test using the raw
`google-genai` SDK in DataRAG's own venv, unmodified, so it was a
pre-existing problem with the key itself, not this project (and it was
blocking DataRAG's own Gemini calls too). **Resolved**: user generated a new
key at Google AI Studio and ran `python run.py` live -- confirmed working
(e.g. the R03/R04 specialist correctly reasoned about not inferring a
corrected account number and proposed `request_correction`).

**New constraint discovered from live use**: the Gemini free tier caps
`gemini-2.5-flash` at 20 requests/day, and each specialist call in
`agents.py::_run_specialist` costs 2 requests (one tool-call turn, one
`with_structured_output` turn) -- so a full 8-case batch can burn ~16-20
requests and hit `429 RESOURCE_EXHAUSTED` partway through repeated test
runs. Documented in README's "Known limitations" and in
`docs/Implementation_Report.docx` section 6. Not a code bug.

## Streamlit UI added (`app.py`)

User asked for a UI instead of the CLI y/n prompt. Built `app.py` mirroring
`DataRAG/app.py`'s Streamlit conventions (`st.set_page_config`, sidebar,
`sys.path.insert` for the `src` imports). Same `build_graph()` from
`src/graph.py` -- no duplicate pipeline logic.

Key implementation detail: LangGraph's `interrupt()`/`Command(resume=...)`
flow needed `st.session_state` to hold the compiled graph
(`@st.cache_resource`), the case list, a running index, accumulated
results, and the current pending-interrupt payload, since Streamlit reruns
the whole script on every widget click. The main script body is a `while`
loop that auto-advances through tier A/D cases (no human input needed) and
only stops to render the Approve/Reject panel when it actually hits a tier
B/C interrupt.

Refactored `src/report.py` to split `build_audit_trail()` /
`summarize_statuses()` / `save_audit_trail()` out of `print_and_save_report()`
so `run.py` (CLI) and `app.py` (Streamlit) share the same data-building
code instead of duplicating it.

**Verified** using `streamlit.testing.v1.AppTest` (not just a bare curl to
the port, which only checks the server is alive, not that the script runs
without error): page loads with no exceptions, a real Gemini call renders
correctly in the approval panel, clicking Approve resumes the interrupt and
advances to the next case's live Gemini call. Testing was stopped there
deliberately to avoid burning through the free-tier quota further; the
tier-D-always-denies property was already proven mechanically via the
earlier stub-based graph test, not re-tested live.

## Implementation report added (`docs/`)

User asked for a high-level Word doc explaining the scripts and data flow,
with a small diagram. Added:
- `docs/generate_diagram.py` -- matplotlib flow diagram, color-coded by
  trust boundary (deterministic/bounded-LLM/HITL/terminal), saved as
  `architecture_diagram.png`.
- `docs/build_report.py` -- python-docx report generator, styled similarly
  to `payment_reconciliation_report_work/build_report.py` (same color
  palette/heading conventions) but much shorter. Produces
  `docs/Implementation_Report.docx`: purpose/scope, the diagram, a 12-row
  step-by-step data-flow table, a script-reference table, run instructions
  (CLI + Streamlit), and known limitations.
- Regenerate either after code changes: `python docs/generate_diagram.py
  && python docs/build_report.py`.

README.md updated to reference `memory.md` and `docs/Implementation_Report.docx`,
document both entry points (`run.py` and `streamlit run app.py`), and list
the new files.

## Environment notes worth remembering

- This machine sits behind an SSL-inspecting proxy (Avast/corporate). Both
  `pip install` and Gemini API calls fail with `CERTIFICATE_VERIFY_FAILED`
  unless pointed at a combined CA bundle. A working bundle already exists
  at `C:\Projects\DataRAG\data\combined_ca_bundle.pem` -- reused here rather
  than regenerated. `pip install` needs `--cert <bundle>` explicitly; the
  Gemini/gRPC calls pick up the bundle automatically from the
  `SSL_CERT_FILE` / `REQUESTS_CA_BUNDLE` / `GRPC_DEFAULT_SSL_ROOTS_FILE_PATH`
  env vars once `.env` is loaded via `python-dotenv`.
- `langchain_google_genai.ChatGoogleGenerativeAI` does **not** automatically
  read `GEMINI_API_KEY` (that's DataRAG's own convention, read manually via
  `os.environ.get("GEMINI_API_KEY")` and passed to `genai.Client`) -- it
  needs the key passed explicitly as `google_api_key=...` in the
  constructor. See `src/agents.py::get_model()`.
