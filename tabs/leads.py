"""
leads.py — the "Leads" tab: the main table with search, filters and sorting.

Below the table, the selected lead gets a "Quick actions" panel:
* change its stage (and give a lost reason when needed),
* add a dated note to its timeline,
* open it in the Add / Edit tab,
* see its full activity timeline.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date

import pandas as pd
import streamlit as st

import db
from tabs.components import fmt_date, lead_label, render_timeline, set_flash, show_flash
from constants import APPROVAL_OPTIONS, CLOSED_STAGES, STAGES

# Label shown in the dropdown -> (column to sort by, ascending?)
SORT_OPTIONS = {
    "Score (high → low)": ("lead_score", False),
    "Score (low → high)": ("lead_score", True),
    "Win % (high → low)": ("win_probability", False),
    "Newest first": ("id", False),
    "Company (A → Z)": ("company_name", True),
    "Next follow-up (soonest)": ("_next_sort", True),
}


def _table_key(**filters) -> str:
    """A short key that changes whenever the filters or the sort order change.

    The table widget uses this key, so when the user sees a different set of
    rows the previous row selection is dropped instead of pointing at the
    wrong lead.
    """
    raw = json.dumps(filters, sort_keys=True, default=str)
    return "leads_table_" + hashlib.md5(raw.encode()).hexdigest()[:10]


def _filtered_df(df: pd.DataFrame, search: str, countries: list[str], stages: list[str],
                 approvals: list[str], sources: list[str], show_closed: bool) -> pd.DataFrame:
    """Apply the search box and the four drop-down filters to the leads table."""
    out = df.copy()
    if not show_closed:
        out = out[~out["stage"].isin(CLOSED_STAGES)]
    if countries:
        out = out[out["country"].replace("", "(not set)").isin(countries)]
    if stages:
        out = out[out["stage"].isin(stages)]
    if approvals:
        out = out[out["approved_by_mumbai_office"].isin(approvals)]
    if sources:
        out = out[out["source"].replace("", "(not set)").isin(sources)]
    needle = search.strip().lower()
    if needle:
        searchable = ["company_name", "contact_person", "email", "city", "country",
                      "product_interest", "current_supplier", "notes"]
        haystack = out[searchable].fillna("").agg(" ".join, axis=1).str.lower()
        out = out[haystack.str.contains(needle, regex=False)]
    return out


def _display_df(df: pd.DataFrame) -> pd.DataFrame:
    """Columns and headings shown in the table (in this order)."""
    return pd.DataFrame({
        "ID": df["id"].astype(int),
        "Company": df["company_name"],
        "Contact": df["contact_person"].replace("", "—"),
        "Country": df["country"].replace("", "—"),
        "Stage": df["stage"],
        "Source": df["source"].replace("", "—"),
        "Score": df["lead_score"].astype(int),
        "Win %": df["win_probability"].astype(int),
        "Est. meters": df["est_order_meters"].astype(int),
        "Approved": df["approved_by_mumbai_office"],
        "Verified": df["verified"],
        "Next follow-up": df["next_followup_date"].map(fmt_date),
    })


def _quick_actions(lead_id: int) -> None:
    """Stage change + dated note for the lead selected in the table."""
    lead = db.get_lead(lead_id)
    if lead is None:
        return

    st.divider()
    st.subheader(f"⚡ Quick actions — {lead['company_name']}")
    st.caption(
        f"{lead_label(lead)} · Contact: {lead['contact_person'] or '—'} "
        f"({lead['phone'] or 'no phone'}) · Last contacted: {fmt_date(lead['last_contacted_date'])} · "
        f"Next follow-up: {fmt_date(lead['next_followup_date'])}"
    )

    col_stage, col_note = st.columns(2)
    with col_stage:
        st.markdown("**Change stage**")
        current_index = STAGES.index(lead["stage"]) if lead["stage"] in STAGES else 0
        new_stage = st.selectbox("New stage", STAGES, index=current_index, key=f"quick_stage_{lead_id}")
        lost_reason = st.text_input("Lost reason (needed if stage = Lost)",
                                    value=lead["lost_reason"], key=f"quick_lost_{lead_id}")
        mark_contacted = st.checkbox(
            "Also set 'last contacted' = today",
            value=STAGES.index(new_stage) >= STAGES.index("Contacted"),
            key=f"quick_contacted_{lead_id}")
        if st.button("💾 Update stage", type="primary", disabled=(new_stage == lead["stage"])):
            if new_stage == "Lost" and not lost_reason.strip():
                st.error("Please write a lost reason first.")
            else:
                changes = {"stage": new_stage, "lost_reason": lost_reason}
                if mark_contacted:
                    changes["last_contacted_date"] = date.today()
                db.update_lead(lead_id, changes)
                set_flash(f"{lead['company_name']}: stage changed to {new_stage}.")
                st.rerun()
        if st.button("✏️ Open in the Add / Edit tab"):
            st.session_state["lead_form_mode"] = "Edit an existing lead"
            st.session_state["edit_lead_id"] = lead_id
            set_flash(f"{lead['company_name']} is loaded in the editor — switch to the **Add / Edit Lead** tab.", "info")
            st.rerun()

    with col_note:
        st.markdown("**Add a dated note**")
        # The version number is part of the key so the box is empty again after a note is saved.
        version = st.session_state.get("quick_note_version", 0)
        note = st.text_area(
            "Note", height=120, key=f"quick_note_{lead_id}_v{version}",
            placeholder="e.g. Called Fatima — wants 2 containers per quarter.")
        was_contact = st.checkbox("This was a contact — set 'last contacted' = today",
                                  value=False, key=f"quick_note_contact_{lead_id}")
        if st.button("📝 Add note", disabled=not note.strip()):
            db.add_note(lead_id, note, contacted=was_contact)
            st.session_state["quick_note_version"] = version + 1
            set_flash("Note added to the timeline.")
            st.rerun()

    st.markdown("**Activity timeline**")
    render_timeline(lead_id)


def render() -> None:
    st.title("👥 Leads")
    show_flash()

    df = db.get_leads_df()
    if df.empty:
        st.info("No leads yet. Add one under **Add / Edit Lead**, or load the sample data from the sidebar.")
        return

    # Filters ------------------------------------------------------------------
    with st.expander("🔎 Search & filters", expanded=True):
        c1, c2, c3, c4, c5, c6 = st.columns([2.2, 1.2, 1.2, 1.2, 1.2, 1])
        search = c1.text_input("Search", placeholder="company, contact, email, city, product…")
        countries = c2.multiselect("Country", sorted(df["country"].replace("", "(not set)").unique()))
        stages = c3.multiselect("Stage", STAGES)
        approvals = c4.multiselect("Mumbai approval", APPROVAL_OPTIONS)
        sources = c5.multiselect("Source", sorted(df["source"].replace("", "(not set)").unique()))
        show_closed = c6.checkbox("Show Won / Lost", value=True,
                                  help="Untick to hide leads in the Order Won and Lost stages.")
        c7, c8, _ = st.columns([1.5, 1.5, 3])
        sort_label = c7.selectbox("Sort by", list(SORT_OPTIONS))
        filtered = _filtered_df(df, search, countries, stages, approvals, sources, show_closed)
        c8.download_button(
            "⬇️ Export filtered leads (CSV)",
            data=filtered.to_csv(index=False).encode("utf-8"),
            file_name=f"leads_{date.today().isoformat()}.csv",
            mime="text/csv",
        )

    if filtered.empty:
        st.warning("No leads match these filters.")
        return

    # Sorted table with single-row selection -----------------------------------
    sort_col, ascending = SORT_OPTIONS[sort_label]
    filtered = filtered.copy()
    filtered["_next_sort"] = filtered["next_followup_date"].replace("", "9999-12-31")
    filtered = filtered.sort_values(sort_col, ascending=ascending, kind="stable")
    table = _display_df(filtered)
    st.caption(f"{len(table)} lead(s) · click a row to open the quick actions below the table")
    event = st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        key=_table_key(search=search, countries=countries, stages=stages, approvals=approvals,
                       sources=sources, show_closed=show_closed, sort=sort_label),
        on_select="rerun",
        selection_mode="single-row",
        column_config={
            "ID": st.column_config.NumberColumn(width="small"),
            "Company": st.column_config.Column(width="large"),
            "Contact": st.column_config.Column(width="medium"),
            "Score": st.column_config.NumberColumn(format="%d", width="small"),
            "Win %": st.column_config.NumberColumn(format="%d", width="small"),
            "Est. meters": st.column_config.NumberColumn(format="%d", width="small"),
        },
    )

    selected_rows = event.selection.rows
    if selected_rows:
        st.session_state["selected_lead_id"] = int(table.iloc[selected_rows[0]]["ID"])
    else:
        st.session_state["selected_lead_id"] = None

    if st.session_state["selected_lead_id"] is None:
        st.info("👆 Click a row in the table to change its stage or add a note.")
        return
    _quick_actions(st.session_state["selected_lead_id"])
