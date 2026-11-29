"""
dashboard.py — the "Dashboard" tab.

Shows, from top to bottom:
1. six key numbers (open leads, weighted expected volume, won volume,
   follow-ups due today, overdue follow-ups, leads contacted this week),
2. the stage funnel and a bar chart of leads by country (plotly),
3. the table of follow-ups that are due today or overdue.

All numbers are computed from db.get_leads_df() / db.get_followups_df(); the
dashboard itself stores nothing.
"""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

import db
from tabs.components import fmt_date
from constants import CLOSED_STAGES, STAGES


def _funnel_figure(df: pd.DataFrame):
    """Leads per stage as a funnel. Stages with zero leads are left out so the
    funnel only shows the steps that actually have leads."""
    counts = df["stage"].value_counts().reindex(STAGES, fill_value=0)
    counts = counts[counts > 0]
    figure = px.funnel(
        x=counts.values.astype(int),
        y=counts.index,
        title="Leads per stage",
        labels={"x": "Leads", "y": "Stage"},
    )
    figure.update_layout(margin=dict(l=10, r=10, t=50, b=10), height=380)
    return figure


def _country_figure(df: pd.DataFrame):
    """Horizontal bar chart: number of leads per country (open + closed)."""
    data = df.copy()
    data["country"] = data["country"].replace("", "(not set)")
    by_country = data.groupby("country").size().sort_values()
    figure = px.bar(
        x=by_country.values,
        y=by_country.index,
        orientation="h",
        text=by_country.values,
        title="Leads by country",
        labels={"x": "Leads", "y": ""},
    )
    figure.update_layout(margin=dict(l=10, r=10, t=50, b=10), height=380)
    figure.update_traces(textposition="outside", marker_color="#7c4dff")
    return figure


def _followup_table(followups: pd.DataFrame) -> pd.DataFrame:
    """Pretty version of the follow-ups table for the dashboard."""
    return pd.DataFrame({
        "Company": followups["company_name"],
        "Contact": followups["contact_person"].replace("", "—"),
        "Country": followups["country"].replace("", "—"),
        "Stage": followups["stage"],
        "Due": followups["next_followup_date"].map(fmt_date),
        "Days overdue": (-followups["days_due"]).clip(lower=0).astype(int),
    })


def render() -> None:
    st.title("📊 Dashboard")
    df = db.get_leads_df()
    if df.empty:
        st.info("No leads yet. Add one under **Add / Edit Lead**, or load the sample data from the sidebar.")
        return

    today = date.today()
    week_start = today - timedelta(days=today.weekday())  # Monday of the current week

    open_df = df[~df["stage"].isin(CLOSED_STAGES)]
    won_df = df[df["stage"] == "Order Won"]
    followups = db.get_followups_df()

    due_today = int((followups["days_due"] == 0).sum()) if not followups.empty else 0
    overdue = int((followups["days_due"] < 0).sum()) if not followups.empty else 0
    contacted_this_week = int((df["last_contacted_date"].fillna("") >= week_start.isoformat()).sum())

    # Expected volume: each open lead's meters weighted by its win probability.
    weighted_volume = float((open_df["est_order_meters"] * open_df["win_probability"] / 100).sum())
    won_volume = int(won_df["est_order_meters"].sum())
    awaiting_approval = int((open_df["approved_by_mumbai_office"] == "Pending").sum())

    # 1. Key numbers ---------------------------------------------------------
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Open leads", len(open_df))
    c2.metric("Expected volume", f"{weighted_volume:,.0f} m",
              help="Sum of (estimated meters × win %) over open leads.")
    c3.metric("Order Won volume", f"{won_volume:,} m")
    c4.metric("Follow-ups due today", due_today)
    c5.metric("Overdue follow-ups", overdue)
    c6.metric("Contacted this week", contacted_this_week,
              help=f"Leads whose last contacted date is on or after {fmt_date(week_start)}.")
    st.caption(f"{awaiting_approval} open lead(s) are waiting for Mumbai office approval.")

    # 2. Charts ---------------------------------------------------------------
    left, right = st.columns(2)
    with left:
        st.plotly_chart(_funnel_figure(df), width="stretch")
    with right:
        st.plotly_chart(_country_figure(df), width="stretch")

    # 3. Follow-ups that need attention --------------------------------------
    st.subheader("⏰ Follow-ups due today or overdue")
    if followups.empty:
        st.success("No follow-ups scheduled at all.")
        return
    due = followups[followups["days_due"] <= 0]
    if due.empty:
        st.success("Nothing due today and nothing overdue. 🎉")
        return
    st.dataframe(
        _followup_table(due),
        hide_index=True,
        width="stretch",
        column_config={
            "Company": st.column_config.Column(width="large"),
            "Days overdue": st.column_config.NumberColumn(format="%d"),
        },
    )
