"""
db.py — all communication with the SQLite database file `crm.db`.

Why a separate file? The Streamlit tabs (in tabs/) only *call* functions such
as insert_lead() or get_leads_df(); they never write SQL themselves. That keeps
the tabs short and means there is exactly one place to fix a query.

How it works
------------
* connect() opens a short-lived connection, commits on success, rolls back on
  an error and always closes it. That is the simplest safe pattern for a
  single-user local app.
* Dates are stored as text in ISO format 'YYYY-MM-DD' so SQLite sorts them
  correctly and pandas can read them without surprises.
* Every important change (stage change, note, follow-up done, field edit) is
  also written to the `activities` table. That table *is* the lead's history
  timeline, and nothing is ever deleted from it (except with the lead itself).
"""

from __future__ import annotations

import io
import os
import re
import sqlite3
import zipfile
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterator

import pandas as pd

from constants import (
    APPROVAL_OPTIONS,
    CLOSED_STAGES,
    DEFAULT_STAGE,
    FIELD_LABELS,
    LEAD_COLUMNS,
    STAGES,
    STAGE_PROBABILITY,
    YES_NO,
)

# Where the database file lives: next to this file by default. The unit tests
# point it somewhere else through the environment variable CRM_DB_PATH.
DB_PATH = Path(os.environ.get("CRM_DB_PATH", Path(__file__).resolve().parent / "crm.db"))

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Default value for every lead column. clean_lead() fills in anything missing.
LEAD_DEFAULTS: dict[str, Any] = {
    "company_name": "",
    "contact_person": "",
    "role": "",
    "country": "",
    "city": "",
    "email": "",
    "phone": "",
    "website": "",
    "source": "",
    "product_interest": "",
    "est_order_meters": 0,
    "current_supplier": "",
    "stage": DEFAULT_STAGE,
    "lead_score": 0,
    "approved_by_mumbai_office": "Pending",
    "verified": "No",
    "payment_terms": "",
    "lost_reason": "",
    "last_contacted_date": "",
    "next_followup_date": "",
    "notes": "",
    "created_date": "",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id                         INTEGER PRIMARY KEY AUTOINCREMENT,
    company_name               TEXT    NOT NULL,
    contact_person             TEXT    NOT NULL DEFAULT '',
    role                       TEXT    NOT NULL DEFAULT '',
    country                    TEXT    NOT NULL DEFAULT '',
    city                       TEXT    NOT NULL DEFAULT '',
    email                      TEXT    NOT NULL DEFAULT '',
    phone                      TEXT    NOT NULL DEFAULT '',
    website                    TEXT    NOT NULL DEFAULT '',
    source                     TEXT    NOT NULL DEFAULT '',
    product_interest           TEXT    NOT NULL DEFAULT '',
    est_order_meters           INTEGER NOT NULL DEFAULT 0,
    current_supplier           TEXT    NOT NULL DEFAULT '',
    stage                      TEXT    NOT NULL DEFAULT 'New',
    lead_score                 INTEGER NOT NULL DEFAULT 0,
    approved_by_mumbai_office  TEXT    NOT NULL DEFAULT 'Pending',
    verified                   TEXT    NOT NULL DEFAULT 'No',
    payment_terms              TEXT    NOT NULL DEFAULT '',
    lost_reason                TEXT    NOT NULL DEFAULT '',
    notes                      TEXT    NOT NULL DEFAULT '',
    created_date               TEXT    NOT NULL,
    last_contacted_date        TEXT    NOT NULL DEFAULT '',
    next_followup_date         TEXT    NOT NULL DEFAULT ''
);

-- One row per thing that happened to a lead (created / stage_change / note / ...).
CREATE TABLE IF NOT EXISTS activities (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id       INTEGER NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
    activity_type TEXT    NOT NULL,
    detail        TEXT    NOT NULL DEFAULT '',
    activity_date TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_activities_lead ON activities(lead_id);

-- Small key/value table (used now for "sample data loaded?", later for Settings).
CREATE TABLE IF NOT EXISTS app_settings (
    key   TEXT PRIMARY KEY,
    value TEXT
);
"""

FOLLOWUP_COLUMNS = [
    "id",
    "company_name",
    "contact_person",
    "phone",
    "country",
    "stage",
    "next_followup_date",
    "days_due",
    "last_contacted_date",
    "notes",
]


# ---------------------------------------------------------------------------
# Connection helpers
# ---------------------------------------------------------------------------
@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Open a connection, yield it, commit (or roll back) and close it.

    Usage:
        with connect() as conn:
            conn.execute(...)
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # lets us read columns by name: row["company_name"]
    conn.execute("PRAGMA foreign_keys = ON")  # needed for ON DELETE CASCADE
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create the tables if they do not exist yet. Safe to call on every start."""
    with connect() as conn:
        conn.executescript(SCHEMA)


# ---------------------------------------------------------------------------
# Small date helpers (dates are 'YYYY-MM-DD' text in the database)
# ---------------------------------------------------------------------------
def today_str() -> str:
    return date.today().isoformat()


def now_stamp() -> str:
    """Timestamp for activity rows, e.g. '2026-11-29 14:05'."""
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def parse_date(value: Any) -> date | None:
    """Accept None, '', a date, a datetime or 'YYYY-MM-DD' text; return a date or None."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    try:
        return datetime.strptime(text[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _to_iso(value: Any) -> str:
    """Normalise any date-like value to 'YYYY-MM-DD' or '' if empty/invalid."""
    parsed = parse_date(value)
    return parsed.isoformat() if parsed else ""


# ---------------------------------------------------------------------------
# Cleaning and validation
# ---------------------------------------------------------------------------
def clean_lead(data: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of `data` that has every lead column with a clean type.

    * missing keys get the default value,
    * text is stripped of spaces,
    * numbers become ints,
    * dates become 'YYYY-MM-DD' or ''.
    """
    out = dict(LEAD_DEFAULTS)
    for col in LEAD_COLUMNS:
        if col not in data:
            continue
        value = data[col]
        if col in ("est_order_meters", "lead_score"):
            try:
                out[col] = int(float(value))
            except (TypeError, ValueError):
                out[col] = 0
        elif col.endswith("_date"):
            out[col] = _to_iso(value)
        else:
            out[col] = "" if value is None else str(value).strip()
    return out


def validate_lead(data: dict[str, Any]) -> list[str]:
    """Return a list of human-readable problems with `data` (empty list = fine).

    This is called before anything is saved, so bad input never reaches the
    database. The same function will guard the CSV import in Phase 2.
    """
    errors: list[str] = []

    # Missing keys take their default value (the form always sends every
    # field, but a CSV import in Phase 2 might not).
    data = {**LEAD_DEFAULTS, **data}

    company = str(data.get("company_name") or "").strip()
    if not company:
        errors.append("Company name is required.")

    email = str(data.get("email") or "").strip()
    if email and not EMAIL_RE.match(email):
        errors.append(f"The email '{email}' does not look like a valid email address.")

    for col in ("est_order_meters", "lead_score"):
        raw = data.get(col, 0)
        if raw is None or str(raw).strip() == "":
            continue
        try:
            number = int(float(raw))
        except (TypeError, ValueError):
            errors.append(f"{FIELD_LABELS[col]} must be a whole number.")
            continue
        if number < 0:
            errors.append(f"{FIELD_LABELS[col]} cannot be negative.")
        if col == "lead_score" and number > 100:
            errors.append("Lead score must be between 0 and 100.")

    stage = str(data.get("stage") or "").strip()
    if stage not in STAGES:
        errors.append(f"Stage must be one of: {', '.join(STAGES)}.")
    elif stage == "Lost" and not str(data.get("lost_reason") or "").strip():
        errors.append("Please write a lost reason (the stage is 'Lost').")

    if str(data.get("approved_by_mumbai_office") or "").strip() not in APPROVAL_OPTIONS:
        errors.append("Approved by Mumbai office must be Pending, Yes or No.")
    if str(data.get("verified") or "").strip() not in YES_NO:
        errors.append("Verified must be Yes or No.")

    for col in ("last_contacted_date", "next_followup_date"):
        raw = data.get(col)
        if raw not in (None, "") and parse_date(raw) is None:
            errors.append(f"{FIELD_LABELS[col]} must be a real date.")

    return errors


# ---------------------------------------------------------------------------
# Activities (the history timeline)
# ---------------------------------------------------------------------------
def log_activity(conn: sqlite3.Connection, lead_id: int, activity_type: str, detail: str,
                 when: str | None = None) -> None:
    """Write one activity row using an *existing* connection (so it is part of
    the same transaction as the change it describes)."""
    conn.execute(
        "INSERT INTO activities (lead_id, activity_type, detail, activity_date) VALUES (?, ?, ?, ?)",
        (lead_id, activity_type, detail.strip(), when or now_stamp()),
    )


def add_activity(lead_id: int, activity_type: str, detail: str, when: str | None = None) -> None:
    """Write one activity row on its own (used by the sample-data loader)."""
    with connect() as conn:
        log_activity(conn, lead_id, activity_type, detail, when)


def get_activities_df(lead_id: int) -> pd.DataFrame:
    """All activities of one lead, newest first."""
    with connect() as conn:
        return pd.read_sql_query(
            "SELECT activity_date, activity_type, detail FROM activities "
            "WHERE lead_id = ? ORDER BY activity_date DESC, id DESC",
            conn,
            params=(lead_id,),
        )


# ---------------------------------------------------------------------------
# Leads: create / read / update / delete
# ---------------------------------------------------------------------------
def insert_lead(data: dict[str, Any], log_created: bool = True) -> int:
    """Insert a new lead and return its id. `data` may contain any subset of columns."""
    lead = clean_lead(data)
    lead["created_date"] = lead["created_date"] or today_str()
    columns = ", ".join(LEAD_COLUMNS)
    placeholders = ", ".join("?" for _ in LEAD_COLUMNS)
    with connect() as conn:
        cur = conn.execute(
            f"INSERT INTO leads ({columns}) VALUES ({placeholders})",
            [lead[col] for col in LEAD_COLUMNS],
        )
        lead_id = int(cur.lastrowid)
        if log_created:
            log_activity(conn, lead_id, "created", f"Lead created in stage '{lead['stage']}'.",
                         when=f"{lead['created_date']} {datetime.now().strftime('%H:%M')}")
    return lead_id


def get_lead(lead_id: int) -> dict[str, Any] | None:
    """One lead as a plain dict (column name -> value), or None if the id does not exist."""
    with connect() as conn:
        row = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
    return dict(row) if row else None


def get_leads_df() -> pd.DataFrame:
    """All leads as a DataFrame, newest first, plus the column win_probability
    (in %, derived from the stage — see STAGE_PROBABILITY in constants.py)."""
    with connect() as conn:
        df = pd.read_sql_query("SELECT * FROM leads ORDER BY created_date DESC, id DESC", conn)
    if df.empty:
        return pd.DataFrame(columns=["id", *LEAD_COLUMNS, "win_probability"])
    df["win_probability"] = df["stage"].map(STAGE_PROBABILITY).fillna(0).astype(int)
    return df


def _norm(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _disp(value: Any) -> str:
    text = _norm(value)
    return text if text else "—"


def update_lead(lead_id: int, data: dict[str, Any]) -> list[tuple[str, Any, Any]]:
    """Update a lead with the fields given in `data` (other fields stay as they are).

    Returns the list of (column, old value, new value) that actually changed.
    Every change is written to the activity timeline; a stage change gets its
    own 'stage_change' entry.
    """
    old = get_lead(lead_id)
    if old is None:
        raise ValueError(f"There is no lead with id {lead_id}.")

    new = clean_lead({**old, **data})
    new["created_date"] = old["created_date"]  # the creation date never changes

    changes = []
    for col in LEAD_COLUMNS:
        if col != "created_date" and _norm(old[col]) != _norm(new[col]):
            changes.append((col, old[col], new[col]))
    if not changes:
        return []

    columns = [col for col in LEAD_COLUMNS if col != "created_date"]
    assignments = ", ".join(f"{col} = ?" for col in columns)
    with connect() as conn:
        conn.execute(
            f"UPDATE leads SET {assignments} WHERE id = ?",
            [new[col] for col in columns] + [lead_id],
        )
        for col, before, after in changes:
            if col == "stage":
                log_activity(conn, lead_id, "stage_change", f"Stage: {before} → {after}")
            else:
                log_activity(conn, lead_id, "updated",
                             f"{FIELD_LABELS.get(col, col)}: {_disp(before)} → {_disp(after)}")
    return changes


def delete_lead(lead_id: int) -> None:
    """Remove a lead and (thanks to ON DELETE CASCADE) its whole timeline."""
    with connect() as conn:
        conn.execute("DELETE FROM leads WHERE id = ?", (lead_id,))


def add_note(lead_id: int, text: str, contacted: bool = False) -> None:
    """Add a dated note to the timeline. If `contacted` is True, also set the
    lead's last_contacted_date to today."""
    note = text.strip()
    if not note:
        return
    with connect() as conn:
        log_activity(conn, lead_id, "note", note)
        if contacted:
            conn.execute("UPDATE leads SET last_contacted_date = ? WHERE id = ?",
                         (today_str(), lead_id))


# ---------------------------------------------------------------------------
# Follow-ups
# ---------------------------------------------------------------------------
def get_followups_df() -> pd.DataFrame:
    """Open leads that have a next follow-up date.

    The helper column days_due = due date - today:
        negative → overdue, 0 → due today, positive → in the future.
    Rows are sorted with the most overdue first.
    """
    df = get_leads_df()
    if df.empty:
        return pd.DataFrame(columns=FOLLOWUP_COLUMNS)

    is_open = ~df["stage"].isin(CLOSED_STAGES)
    has_date = df["next_followup_date"].fillna("").astype(str).str.strip() != ""
    fu = df[is_open & has_date].copy()
    if fu.empty:
        return pd.DataFrame(columns=FOLLOWUP_COLUMNS)

    today = date.today()
    fu["days_due"] = [
        (parse_date(value) - today).days if parse_date(value) else 9999
        for value in fu["next_followup_date"]
    ]
    fu = fu.sort_values(["days_due", "company_name"]).reset_index(drop=True)
    return fu[FOLLOWUP_COLUMNS]


def complete_followup(lead_id: int, next_days: int, note: str = "") -> date:
    """Mark today's follow-up as done: set last_contacted_date = today,
    next_followup_date = today + next_days, and log it. Returns the new date."""
    next_date = date.today() + timedelta(days=int(next_days))
    with connect() as conn:
        conn.execute(
            "UPDATE leads SET last_contacted_date = ?, next_followup_date = ? WHERE id = ?",
            (today_str(), next_date.isoformat(), lead_id),
        )
        detail = f"Follow-up done. Next follow-up: {next_date.strftime('%d-%b-%Y')}"
        if note.strip():
            detail += f" — {note.strip()}"
        log_activity(conn, lead_id, "followup_done", detail)
    return next_date


def schedule_followup(lead_id: int, days: int) -> date:
    """Set a next follow-up date for a lead that has none (no 'last contacted' change)."""
    next_date = date.today() + timedelta(days=int(days))
    with connect() as conn:
        conn.execute("UPDATE leads SET next_followup_date = ? WHERE id = ?",
                     (next_date.isoformat(), lead_id))
        log_activity(conn, lead_id, "followup_scheduled",
                     f"Follow-up scheduled for {next_date.strftime('%d-%b-%Y')}")
    return next_date


def get_leads_without_followup_df() -> pd.DataFrame:
    """Open leads with no next follow-up date (offered in the Follow-ups tab)."""
    df = get_leads_df()
    cols = ["id", "company_name", "country", "stage", "next_followup_date"]
    if df.empty:
        return pd.DataFrame(columns=cols)
    is_open = ~df["stage"].isin(CLOSED_STAGES)
    has_date = df["next_followup_date"].fillna("").astype(str).str.strip() != ""
    missing = df[is_open & ~has_date]
    return missing[cols].sort_values("company_name").reset_index(drop=True)


# ---------------------------------------------------------------------------
# Counting and settings
# ---------------------------------------------------------------------------
def count_leads() -> int:
    with connect() as conn:
        row = conn.execute("SELECT COUNT(*) AS n FROM leads").fetchone()
    return int(row["n"])


def get_setting(key: str, default: str | None = None) -> str | None:
    with connect() as conn:
        row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO app_settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, str(value)),
        )


def is_sample_loaded() -> bool:
    return get_setting("sample_loaded") == "1"


# ---------------------------------------------------------------------------
# Backup
# ---------------------------------------------------------------------------
def export_backup_zip() -> bytes:
    """All data (leads + activities) as a zip holding two CSV files.
    Ready to pass to st.download_button(data=...)."""
    leads = get_leads_df()
    with connect() as conn:
        activities = pd.read_sql_query(
            "SELECT * FROM activities ORDER BY lead_id, id", conn)
    info = (
        f"Export Lead CRM backup — {now_stamp()}\n"
        f"leads.csv: {len(leads)} rows\nactivities.csv: {len(activities)} rows\n"
        f"win_probability in leads.csv is derived from the stage and can be ignored on restore.\n"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("leads.csv", leads.to_csv(index=False))
        archive.writestr("activities.csv", activities.to_csv(index=False))
        archive.writestr("backup_info.txt", info)
    return buffer.getvalue()
