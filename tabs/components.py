"""
components.py — small UI pieces reused by several tabs.

Keeping them here means a date is shown the same way everywhere, and the
activity timeline is written once but used on both the Leads tab and the
Add/Edit tab.
"""

from __future__ import annotations

import html
from datetime import date
from typing import Any

import streamlit as st

import db

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# Icon shown in front of each activity type on the timeline.
ACTIVITY_ICONS = {
    "created": "🆕",
    "stage_change": "🔄",
    "note": "📝",
    "followup_done": "✅",
    "followup_scheduled": "📅",
    "updated": "✏️",
}


def parse_date(value: Any) -> date | None:
    """Same as db.parse_date (re-exported so tabs only need to import this module)."""
    return db.parse_date(value)


def fmt_date(value: Any) -> str:
    """Format a date-like value as '29-Nov-2026'; empty values become '—'."""
    parsed = parse_date(value)
    if parsed is None:
        return "—"
    return f"{parsed.day:02d}-{MONTHS[parsed.month - 1]}-{parsed.year}"


def lead_label(lead: dict[str, Any]) -> str:
    """Short one-line description of a lead, e.g. '#12 Cape Saree Wholesalers (South Africa) · Negotiation'."""
    parts = [f"#{lead['id']}", lead["company_name"]]
    if lead.get("country"):
        parts.append(f"({lead['country']})")
    parts.append(f"· {lead['stage']}")
    return " ".join(parts)


def set_flash(message: str, kind: str = "success") -> None:
    """Remember a message to show *after* the next rerun (used right after saving)."""
    st.session_state["flash"] = {"kind": kind, "message": message}


def show_flash() -> None:
    """Show and clear the message stored by set_flash(), if there is one."""
    flash = st.session_state.pop("flash", None)
    if flash:
        getattr(st, flash["kind"])(flash["message"])


def render_timeline(lead_id: int, height: int = 340) -> None:
    """Show a lead's activity history, newest first, inside a scrollable box."""
    activities = db.get_activities_df(lead_id)
    if activities.empty:
        st.info("No activity recorded yet for this lead.")
        return

    rows = []
    for activity in activities.itertuples():
        icon = ACTIVITY_ICONS.get(activity.activity_type, "•")
        rows.append(
            "<div style='padding:6px 0; border-bottom:1px solid #eee;'>"
            f"<span style='margin-right:6px'>{icon}</span>"
            f"<span style='color:#888; font-size:0.85em; margin-right:8px'>{html.escape(str(activity.activity_date))}</span>"
            f"{html.escape(str(activity.detail))}</div>"
        )
    st.markdown(
        "<div style='max-height:%dpx; overflow-y:auto; border:1px solid #ddd; "
        "border-radius:8px; padding:4px 12px;'>" % height + "".join(rows) + "</div>",
        unsafe_allow_html=True,
    )
