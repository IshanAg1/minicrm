"""
followups.py — the "Follow-ups" tab.

Lists every open lead with a next follow-up date, most overdue first. Each row
has a "Mark done" button: one click logs the follow-up, sets 'last contacted'
to today and schedules the next one N days ahead (N defaults to 7).

Leads that have no follow-up date at all are listed in an expander at the
bottom so none is forgotten.
"""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

import db
from tabs.components import fmt_date, set_flash, show_flash
from constants import DEFAULT_NEXT_FOLLOWUP_DAYS

VIEW_DUE = "Due today & overdue"
VIEW_WEEK = "Next 7 days"
VIEW_ALL = "All scheduled"
VIEWS = [VIEW_DUE, VIEW_WEEK, VIEW_ALL]


def _filter_view(followups: pd.DataFrame, view: str) -> pd.DataFrame:
    if view == VIEW_DUE:
        return followups[followups["days_due"] <= 0]
    if view == VIEW_WEEK:
        return followups[(followups["days_due"] > 0) & (followups["days_due"] <= 7)]
    return followups


def _due_cell(days_due: int, due_date: str) -> None:
    """Coloured 'when is it due' text: red = overdue, orange = today, green = later.

    Note: Streamlit's ":red[...]" colour syntax is not processed inside raw HTML
    (unsafe_allow_html=True), so real <span> tags are used here instead.
    """
    pad = "<div style='padding-top:26px'>"
    if days_due < 0:
        colored = f"<span style='color:#d32f2f; font-weight:600'>🔴 {abs(days_due)} day(s) overdue</span>"
    elif days_due == 0:
        colored = "<span style='color:#ef6c00; font-weight:600'>🟠 Due today</span>"
    else:
        colored = f"<span style='color:#2e7d32'>🟢 in {days_due} day(s)</span>"
    st.markdown(pad + colored + f"<br>{fmt_date(due_date)}</div>", unsafe_allow_html=True)


def _followup_rows(rows: pd.DataFrame) -> None:
    for row in rows.itertuples():
        company_col, due_col, stage_col, days_col, button_col = st.columns([5, 3, 2, 1.4, 2])
        with company_col:
            st.markdown(
                f"<b>{html.escape(str(row.company_name))}</b><br>"
                f"<small>{html.escape(str(row.contact_person) or '—'} · "
                f"{html.escape(str(row.country) or '—')} · {html.escape(str(row.phone))}</small>",
                unsafe_allow_html=True)
        with due_col:
            _due_cell(row.days_due, row.next_followup_date)
        with stage_col:
            st.markdown(f"<div style='padding-top:26px'>{html.escape(str(row.stage))}</div>",
                        unsafe_allow_html=True)
        with days_col:
            next_days = st.number_input("Next in (days)", min_value=1, max_value=90,
                                        value=DEFAULT_NEXT_FOLLOWUP_DAYS,
                                        key=f"next_days_{row.id}")
        with button_col:
            st.write("")
            if st.button("✅ Mark done", key=f"done_{row.id}", width="stretch",
                         help="Logs the follow-up, sets 'last contacted' to today and schedules the next one."):
                next_date = db.complete_followup(row.id, next_days)
                set_flash(f"{row.company_name}: follow-up done. Next follow-up on {fmt_date(next_date)}.")
                st.rerun()


def _unscheduled_section() -> None:
    missing = db.get_leads_without_followup_df()
    if missing.empty:
        return
    with st.expander(f"📌 {len(missing)} open lead(s) with no follow-up scheduled"):
        for row in missing.itertuples():
            text_col, days_col, button_col = st.columns([5, 2, 2])
            text_col.markdown(
                f"**{html.escape(str(row.company_name))}** · "
                f"{html.escape(str(row.country) or '—')} · {html.escape(str(row.stage))}")
            days = days_col.number_input("in (days)", min_value=1, max_value=90,
                                         value=DEFAULT_NEXT_FOLLOWUP_DAYS, key=f"sched_days_{row.id}")
            if button_col.button("📅 Schedule", key=f"sched_btn_{row.id}"):
                next_date = db.schedule_followup(row.id, days)
                set_flash(f"{row.company_name}: follow-up scheduled for {fmt_date(next_date)}.")
                st.rerun()


def render() -> None:
    st.title("⏰ Follow-ups")
    show_flash()
    st.caption(f"Today is {fmt_date(db.today_str())}")

    followups = db.get_followups_df()
    if followups.empty:
        st.info("No open lead has a follow-up date yet. Set one on the Leads tab "
                "(quick actions → Add note) or in the Add / Edit form.")
        _unscheduled_section()
        return

    overdue = int((followups["days_due"] < 0).sum())
    today = int((followups["days_due"] == 0).sum())
    c1, c2, c3 = st.columns(3)
    c1.metric("Overdue", overdue)
    c2.metric("Due today", today)
    c3.metric("Total scheduled", len(followups))

    view = st.radio("Show", VIEWS, horizontal=True, label_visibility="collapsed")
    rows = _filter_view(followups, view)
    st.caption(f"{len(rows)} follow-up(s) in this view · 'Mark done' schedules the next one in the number of days you set")
    if rows.empty:
        st.success("Nothing here. 🎉")
    _followup_rows(rows)

    st.divider()
    _unscheduled_section()
