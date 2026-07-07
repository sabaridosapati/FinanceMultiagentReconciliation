"""Generates the implementation report (docx) for this prototype.
Run: python docs/build_report.py"""

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

OUT = Path(__file__).parent / "Implementation_Report.docx"
DIAGRAM = Path(__file__).parent / "architecture_diagram.png"

NAVY = "17365D"
BLUE = "2F5597"
TEAL = "0F6B78"
LIGHT_BLUE = "D9EAF7"
LIGHT_GRAY = "F2F4F7"
DARK = "1F2937"
GREEN = "006100"
AMBER = "9C6500"


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def add_heading(doc, text, level=1):
    p = doc.add_heading(text, level=level)
    p.paragraph_format.keep_with_next = True
    return p


def add_body(doc, text):
    p = doc.add_paragraph()
    p.add_run(text)
    return p


def add_bullets(doc, items):
    for item in items:
        doc.add_paragraph(item, style="List Bullet")


def add_callout(doc, title, text, kind="info"):
    fills = {"info": LIGHT_BLUE, "decision": "E2F0D9", "caution": "FFF2CC"}
    colors = {"info": BLUE, "decision": GREEN, "caution": AMBER}
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = table.cell(0, 0)
    set_cell_shading(cell, fills[kind])
    p = cell.paragraphs[0]
    r = p.add_run(title + "\n")
    r.bold = True
    r.font.color.rgb = RGBColor.from_string(colors[kind])
    p.add_run(text)
    doc.add_paragraph()


def add_table(doc, headers, rows, widths=None, font_size=9.0):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    hdr = table.rows[0]
    for i, h in enumerate(headers):
        cell = hdr.cells[i]
        set_cell_shading(cell, NAVY)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        run = cell.paragraphs[0].add_run(str(h))
        run.bold = True
        run.font.color.rgb = RGBColor(255, 255, 255)
        run.font.size = Pt(font_size)
    for row_i, row in enumerate(rows):
        cells = table.add_row().cells
        for i, val in enumerate(row):
            if row_i % 2 == 1:
                set_cell_shading(cells[i], LIGHT_GRAY)
            r = cells[i].paragraphs[0].add_run(str(val))
            r.font.size = Pt(font_size)
    if widths:
        for row in table.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Inches(w)
    doc.add_paragraph()
    return table


doc = Document()
sec = doc.sections[0]
sec.top_margin = Inches(0.8)
sec.bottom_margin = Inches(0.75)
sec.left_margin = Inches(0.85)
sec.right_margin = Inches(0.85)

styles = doc.styles
normal = styles["Normal"]
normal.font.name = "Aptos"
normal.font.size = Pt(10.5)
normal.font.color.rgb = RGBColor.from_string(DARK)
normal.paragraph_format.space_after = Pt(6)
normal.paragraph_format.line_spacing = 1.12
for name, size, color, before, after in [
    ("Title", 26, NAVY, 0, 8),
    ("Subtitle", 13, TEAL, 0, 6),
    ("Heading 1", 16, NAVY, 16, 8),
    ("Heading 2", 12.5, BLUE, 12, 5),
]:
    st = styles[name]
    st.font.name = "Aptos Display" if name != "Normal" else "Aptos"
    st.font.size = Pt(size)
    st.font.color.rgb = RGBColor.from_string(color)
    st.font.bold = name != "Subtitle"
    st.paragraph_format.space_before = Pt(before)
    st.paragraph_format.space_after = Pt(after)

footer = sec.footer.paragraphs[0]
footer.text = "Multi-Agent Payment Reconciliation -- Prototype Implementation Report"
footer.style = doc.styles["Normal"]
for run in footer.runs:
    run.font.size = Pt(8)
    run.font.color.rgb = RGBColor.from_string("5B6573")

# ---- Cover ----
p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(90)
r = p.add_run("MULTI-AGENT PAYMENT RECONCILIATION\n")
r.bold = True
r.font.size = Pt(16)
r.font.color.rgb = RGBColor.from_string(TEAL)
r = p.add_run("Prototype Implementation Report")
r.bold = True
r.font.size = Pt(26)
r.font.color.rgb = RGBColor.from_string(NAVY)

p = doc.add_paragraph()
r = p.add_run("How the system is built, how a case flows through it end to end, and how to run it.")
r.font.size = Pt(13)
r.font.color.rgb = RGBColor.from_string(BLUE)
p.paragraph_format.space_after = Pt(20)

add_table(doc, ["Item", "Value"], [
    ["Project", "c:\\Projects\\MultiagentPayment"],
    ["Nature", "Working prototype using synthetic ACH data -- not a production system"],
    ["Basis", "Scaled-down implementation of the architecture recommended in\npayment_reconciliation_report_work\\build_report.py"],
    ["Orchestration", "LangGraph StateGraph"],
    ["LLM provider", "Google Gemini (langchain-google-genai)"],
    ["Interfaces", "CLI (run.py) and Streamlit UI (app.py)"],
], widths=[1.5, 5.0], font_size=9.5)

add_callout(
    doc, "Core design idea",
    "Deterministic code does everything that must be exact: parsing, return-code taxonomy, "
    "policy, execution, and verification. Bounded LLM agents are used only for the residual "
    "ambiguous exceptions, as read-only investigators that propose a resolution -- they never "
    "execute one.",
    "decision",
)
doc.add_page_break()

# ---- 1. Purpose ----
add_heading(doc, "1. Purpose and scope", 1)
add_body(
    doc,
    "This report explains, at implementation level, how the prototype works: what each script "
    "does, and how a single ACH exception case flows through the system from the raw batch file "
    "to a closed, audited case. It accompanies plan.md (the original design document) and "
    "memory.md (the running decision log)."
)
add_body(
    doc,
    "Scope is deliberately small: 25 synthetic ACH transactions, 8 of them returned with a code "
    "spanning three exception categories, no real bank systems, and a JSON file standing in for "
    "a core ledger. The goal is to prove the architectural pattern works end to end, not to "
    "process real payments."
)

# ---- 2. Architecture diagram ----
add_heading(doc, "2. Architecture and flow diagram", 1)
add_body(
    doc,
    "The diagram below shows the full path a case takes, colour-coded by trust boundary: "
    "deterministic code (blue), bounded LLM agents (teal), and human-in-the-loop steps (amber)."
)
doc.add_picture(str(DIAGRAM), width=Inches(5.6))
last_paragraph = doc.paragraphs[-1]
last_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
doc.add_page_break()

# ---- 3. Step-by-step data flow ----
add_heading(doc, "3. Step-by-step data flow", 1)
flow = [
    ["1", "Generate dummy data", "data/generate_dummy_data.py",
     "Writes ach_originated.csv (25 transactions), ach_returns.csv (8 returns), and two mock "
     "read-only reference files: customer_master.json and routing_directory.json."],
    ["2", "Parse", "src/parsing.py",
     "Reads the two CSVs into typed TransactionRecord objects. Pure deterministic code -- "
     "parsing never touches an LLM, so record completeness is never a judgment call."],
    ["3", "Correlate", "src/correlate.py",
     "Joins each return back to its originated transaction by trace_id and creates one "
     "ExceptionCase per match, each with its own case_id (case isolation)."],
    ["4", "Taxonomy lookup", "src/taxonomy.py",
     "Exact dictionary lookup of the return code -> category and default risk tier. R03/R04 "
     "are correctly tagged as account exceptions; R05/R07/R10/R29 are hardcoded to tier D."],
    ["5", "Triage / route", "src/graph.py (triage, route_to_specialist)",
     "Marks the case as INVESTIGATING and routes it to the matching specialist purely by a "
     "dictionary lookup on category -- no model decides the routing."],
    ["6", "Specialist investigation", "src/agents.py",
     "Exactly one bounded LLM call per case: the assigned specialist is given one read-only "
     "tool (from src/tools.py), must cite the tool's result as evidence, and returns a typed "
     "ProposedAction. The authorization/compliance specialist's output is restricted in code "
     "to escalate/deny only."],
    ["7", "Resolution planner", "src/agents.py (resolution_planner)",
     "Pass-through in this prototype -- kept as a named step for architectural symmetry with "
     "the source report, without adding a needless model call."],
    ["8", "Policy gate", "src/policy.py",
     "Deterministic risk-tier decision. Tier D always denies, regardless of the proposal's "
     "action or confidence. Tier B drops to C if confidence is below 0.6."],
    ["9", "Human approval (tier B/C only)", "src/graph.py (human_approval) + run.py / app.py",
     "LangGraph interrupt() pauses the graph and hands the proposal, evidence, and policy "
     "reason to the operator -- a CLI y/n prompt in run.py, or Approve/Reject buttons in "
     "app.py. Resuming calls Command(resume=decision)."],
    ["10", "Execute", "src/execution.py (issue_command, execute)",
     "Writes one command to data/ledger.json keyed by an idempotency hash of the proposal, "
     "then simulates the external call and records a receipt."],
    ["11", "Verify", "src/execution.py (verify)",
     "Independently re-reads the ledger from disk (not the in-memory object from the execute "
     "step) and confirms the receipt is present before marking the case VERIFIED."],
    ["12", "Report", "src/report.py",
     "Builds a per-case audit trail (specialist, proposal, policy decision, approval, "
     "execution receipt, verification result) and a batch status summary, saved to "
     "data/audit_trail.json."],
]
add_table(doc, ["#", "Stage", "Where", "What happens"], flow, widths=[0.3, 1.3, 1.7, 3.3], font_size=8.2)

# ---- 4. Script reference ----
add_heading(doc, "4. Script reference", 1)
scripts = [
    ["data/generate_dummy_data.py", "Fabricates all synthetic input data. Run once, or automatically on first launch."],
    ["src/schemas.py", "Pydantic models shared by every stage: TransactionRecord, ExceptionCase, ProposedAction, PolicyResult, ApprovalRecord."],
    ["src/taxonomy.py", "Exact, versioned ACH return-code -> category/tier lookup table."],
    ["src/parsing.py", "Deterministic CSV parsing into TransactionRecord objects."],
    ["src/correlate.py", "Joins originated transactions to returns; produces one ExceptionCase per match."],
    ["src/policy.py", "Deterministic policy gate; tier D always denies regardless of any proposal."],
    ["src/tools.py", "Read-only mock tools (customer record, routing participant, balance snapshot) -- no write/posting functions exist here."],
    ["src/agents.py", "The three bounded LLM specialist agents, plus the pass-through resolution planner."],
    ["src/graph.py", "LangGraph StateGraph wiring every stage above into one pipeline; owns the trust-boundary routing."],
    ["src/execution.py", "Simulated command ledger: issue_command, execute, verify, and the action_digest/idempotency key."],
    ["src/report.py", "Shared audit-trail/summary builders used by both run.py and app.py."],
    ["run.py", "CLI entry point -- processes the full batch with y/n console prompts for approval."],
    ["app.py", "Streamlit UI entry point -- same graph, Approve/Reject buttons instead of console prompts."],
    ["docs/generate_diagram.py / build_report.py", "Generate the architecture diagram and this report."],
]
add_table(doc, ["Script", "Role"], scripts, widths=[2.1, 4.5], font_size=8.6)

# ---- 5. Running it ----
add_heading(doc, "5. How to run it", 1)
add_heading(doc, "5.1 Command line", 2)
add_bullets(doc, [
    "Activate the venv: paymentrecon\\Scripts\\activate",
    "Install dependencies: pip install -r requirements.txt (use --cert <bundle> if behind an SSL-inspecting proxy)",
    "Copy .env.example to .env and set GEMINI_API_KEY",
    "Run: python run.py -- prompts Approve? [y/n] at the console for each tier B/C case",
])
add_heading(doc, "5.2 Streamlit UI", 2)
add_bullets(doc, [
    "Same setup as above, then: streamlit run app.py",
    "Opens at http://localhost:8501; tier B/C cases show an Approve/Reject panel with the "
    "proposal, confidence, rationale, evidence, and policy reason",
    "Tier D cases resolve to CLOSED with no prompt at all, by design",
    "\"Restart batch\" in the sidebar resets the ledger and re-runs from case 1",
])

# ---- 6. Known limitations ----
add_heading(doc, "6. Known limitations", 1)
add_bullets(doc, [
    "This is a prototype: execution/posting is a local JSON file, not a real core-banking ledger.",
    "Gemini's free tier allows 20 requests/day per model; each specialist call uses 2 requests, "
    "so a full 8-case batch can exhaust the daily quota during repeated testing.",
    "The in-memory LangGraph checkpointer logs a non-fatal \"deserializing unregistered type\" "
    "warning for the custom Pydantic/enum state -- fine for this prototype's single-run "
    "approval flow, but a production checkpointer would need these types registered.",
    "Only 3 exception categories and 8 return codes are covered; a production system would "
    "need the full ACH/ISO 20022 code set and additional specialists.",
])

props = doc.core_properties
props.title = "Multi-Agent Payment Reconciliation - Prototype Implementation Report"
props.subject = "Implementation walkthrough: scripts, data flow, and usage"
props.comments = "Describes the working prototype in c:\\Projects\\MultiagentPayment."

OUT.parent.mkdir(parents=True, exist_ok=True)
doc.save(OUT)
print(f"Wrote {OUT}")
