"""
constants.py — the "lookup tables" of the app.

Everything that is a fixed list (pipeline stages, lead sources, approval
options, the order of fields on the form...) lives here once, so the form,
the filters and the dashboard charts all use exactly the same spelling.
If you ever want to rename a stage, change it here only.

No Streamlit and no database code in this file: it is pure data, so it is
easy to read and easy to reuse later (e.g. in scoring.py in Phase 2).
"""

from __future__ import annotations

APP_TITLE = "Export Lead CRM"
DB_FILENAME = "crm.db"

# Default value in the Follow-ups tab for "mark done and set next follow-up in N days".
DEFAULT_NEXT_FOLLOWUP_DAYS = 7

# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------
# Order matters: the dashboard funnel and the sample-data history both use it.
STAGES = [
    "New",
    "Researched",
    "Approved",
    "Contacted",
    "Replied",
    "Samples Sent",
    "Negotiation",
    "Order Won",
    "Lost",
]
DEFAULT_STAGE = "New"
CLOSED_STAGES = ["Order Won", "Lost"]  # a lead here no longer needs follow-ups

# Base win probability (in %) for each stage. Phase 2 will make these numbers
# editable on a Settings screen and add score points on top of them.
STAGE_PROBABILITY = {
    "New": 2,
    "Researched": 4,
    "Approved": 5,
    "Contacted": 8,
    "Replied": 20,
    "Samples Sent": 35,
    "Negotiation": 55,
    "Order Won": 100,
    "Lost": 0,
}

SOURCES = ["Volza", "Seair", "IndiaMART", "LinkedIn", "Trade fair", "Referral", "Other"]
APPROVAL_OPTIONS = ["Pending", "Yes", "No"]  # approved_by_mumbai_office
YES_NO = ["No", "Yes"]  # verified

# ---------------------------------------------------------------------------
# Lead fields and the Add/Edit form layout
# ---------------------------------------------------------------------------
# Each field is a tuple: (column name in the database, label on screen, widget kind, options)
#   widget kind: "text", "textarea", "int", "score", "date" or "select"
#   options:     only used by "select" (the list of allowed values)
# The form builder in tabs/lead_form.py reads this list, so adding a field here
# (and a column in db.py) automatically adds it to the form.
FORM_SECTIONS = [
    (
        "Who they are",
        [
            ("company_name", "Company name *", "text", None),
            ("contact_person", "Contact person", "text", None),
            ("role", "Role / job title", "text", None),
            ("country", "Country", "text", None),
            ("city", "City", "text", None),
            ("email", "Email", "text", None),
            ("phone", "WhatsApp / phone", "text", None),
            ("website", "LinkedIn / website URL", "text", None),
        ],
    ),
    (
        "What they buy",
        [
            ("source", "Source", "select", SOURCES),
            ("product_interest", "Product interest", "text", None),
            ("est_order_meters", "Estimated order size (meters)", "int", None),
            ("current_supplier", "Current supplier (if known)", "text", None),
        ],
    ),
    (
        "Pipeline status",
        [
            ("stage", "Stage", "select", STAGES),
            ("lead_score", "Lead score (0–100)", "score", None),
            ("approved_by_mumbai_office", "Approved by Mumbai office", "select", APPROVAL_OPTIONS),
            ("verified", "Verified company", "select", YES_NO),
            ("payment_terms", "Payment terms agreed", "text", None),
            ("lost_reason", "Lost reason (needed when stage = Lost)", "text", None),
        ],
    ),
    (
        "Dates and notes",
        [
            ("last_contacted_date", "Last contacted date", "date", None),
            ("next_followup_date", "Next follow-up date", "date", None),
            ("notes", "Notes", "textarea", None),
        ],
    ),
]

# Every lead column in database order. created_date is set automatically on
# insert, which is why it is not on the form.
LEAD_COLUMNS = [field[0] for _, fields in FORM_SECTIONS for field in fields] + ["created_date"]

# Column name -> readable label (used when writing "what changed" to the timeline).
FIELD_LABELS = {field[0]: field[1].rstrip(" *") for _, fields in FORM_SECTIONS for field in fields}
FIELD_LABELS["created_date"] = "Created date"
