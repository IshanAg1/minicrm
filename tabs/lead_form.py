"""
lead_form.py — the "Add / Edit Lead" tab: one form for every lead field.

The form is built from constants.FORM_SECTIONS, so the fields on screen and
the database columns always match. Before saving, db.validate_lead() checks
the input; the user sees every problem at once instead of a crash.

In edit mode the lead's activity timeline and a (confirmed) delete button
are shown next to the form.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

import db
from tabs.components import fmt_date, parse_date, render_timeline, set_flash, show_flash
from constants import FORM_SECTIONS

MODE_ADD = "Add a new lead"
MODE_EDIT = "Edit an existing lead"


def _field_widget(kind: str, label: str, value: Any, options: list[str] | None):
    """Create the Streamlit widget that matches a field kind and return its value."""
    if kind == "text":
        return st.text_input(label, value="" if value is None else str(value))
    if kind == "textarea":
        return st.text_area(label, value="" if value is None else str(value), height=120)
    if kind == "int":
        return st.number_input(label, min_value=0, max_value=1_000_000, value=int(value or 0), step=500)
    if kind == "score":
        return st.slider(label, min_value=0, max_value=100, value=int(value or 0),
                         help="Manual score in Phase 1. Phase 2 will calculate it from stage and bonus points.")
    if kind == "date":
        return st.date_input(label, value=parse_date(value), format="DD/MM/YYYY",
                             help="Leave empty if not set.")
    if kind == "select":
        index = options.index(value) if value in options else None
        return st.selectbox(label, options, index=index, placeholder="— not set —")
    raise ValueError(f"Unknown widget kind '{kind}'")


def _lead_form(form_key: str, current: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Draw the form with `current` values as defaults.

    Returns (values typed by the user, was the save button pressed?).
    Short fields go in two columns; long text areas use the full width.
    """
    values: dict[str, Any] = {}
    with st.form(key=form_key):
        for section_title, fields in FORM_SECTIONS:
            st.markdown(f"##### {section_title}")
            left, right = st.columns(2)
            short_fields = [field for field in fields if field[2] != "textarea"]
            for position, (key, label, kind, options) in enumerate(short_fields):
                with left if position % 2 == 0 else right:
                    values[key] = _field_widget(kind, label, current.get(key), options)
            for key, label, kind, options in fields:
                if kind == "textarea":
                    values[key] = _field_widget(kind, label, current.get(key), options)
        submitted = st.form_submit_button("💾 Save lead", type="primary")
    return values, submitted


def _delete_section(lead: dict[str, Any]) -> None:
    with st.expander("🗑️ Delete this lead"):
        st.warning("This removes the lead **and its whole activity timeline**. "
                   "There is no undo — take a backup from the sidebar first if you are unsure.")
        confirm = st.checkbox(f"Yes, delete #{lead['id']} {lead['company_name']}",
                              key=f"confirm_delete_{lead['id']}")
        if st.button("Delete lead", type="primary", disabled=not confirm):
            db.delete_lead(lead["id"])
            set_flash(f"Lead #{lead['id']} ({lead['company_name']}) deleted.", "warning")
            st.rerun()


def render() -> None:
    st.title("➕ Add / Edit Lead")
    show_flash()

    mode = st.radio("What do you want to do?", [MODE_ADD, MODE_EDIT], horizontal=True,
                    label_visibility="collapsed", key="lead_form_mode")

    # Add mode starts from the column defaults (stage 'New', approval 'Pending', ...)
    # so every drop-down has a sensible value right away.
    lead: dict[str, Any] = dict(db.LEAD_DEFAULTS)
    lead_id: int | None = None
    if mode == MODE_EDIT:
        leads = db.get_leads_df()
        if leads.empty:
            st.info("There are no leads to edit yet. Add one first.")
            return
        labels = {
            int(row.id): f"#{row.id} · {row.company_name} ({row.country or '—'}) · {row.stage}"
            for row in leads.itertuples()
        }
        lead_id = st.selectbox("Lead to edit", leads["id"].tolist(),
                               format_func=lambda value: labels.get(int(value), str(value)),
                               key="edit_lead_id")
        lead = db.get_lead(lead_id)
        st.caption(f"Created {fmt_date(lead['created_date'])} · "
                   f"last contacted {fmt_date(lead['last_contacted_date'])} · "
                   f"next follow-up {fmt_date(lead['next_followup_date'])}")

    # The version number makes a *fresh* form after every save, so the fields
    # show the saved values (edit) or are empty again (add).
    version = st.session_state.get("lead_form_version", 0)
    form_key = f"lead_form_{lead_id or 'new'}_v{version}"
    values, submitted = _lead_form(form_key, lead)

    if submitted:
        errors = db.validate_lead(values)
        if errors:
            for error in errors:
                st.error(error)
        elif mode == MODE_ADD:
            new_id = db.insert_lead(values)
            st.session_state["lead_form_version"] = version + 1
            set_flash(f"Lead #{new_id} ({values['company_name'].strip()}) saved.")
            st.rerun()
        else:
            changes = db.update_lead(lead_id, values)
            st.session_state["lead_form_version"] = version + 1
            set_flash(f"Saved. {len(changes)} change(s) written to the timeline."
                      if changes else "Saved. Nothing had changed.")
            st.rerun()

    if mode == MODE_EDIT and lead_id is not None:
        st.divider()
        left, right = st.columns([3, 2])
        with left:
            st.markdown("**Activity timeline**")
            render_timeline(lead_id)
        with right:
            _delete_section(lead)
