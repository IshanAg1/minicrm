"""
app.py — the entry point. Start the app with:

    streamlit run app.py

Only three things happen here:
1. configure the page (title, wide layout),
2. make sure crm.db exists (tables are created on the first run),
3. build the sidebar navigation (Dashboard, Leads, Add / Edit Lead, Follow-ups)
   and run the selected tab.

Below the navigation the sidebar also offers the sample-data loader and the
one-click backup. The tabs themselves live in the tabs/ folder.
"""

from datetime import date

import streamlit as st

import db
from constants import APP_TITLE
from sample_data import load_sample_data
from tabs import dashboard, followups, lead_form, leads
from tabs.components import set_flash

# 1. Page configuration (must be the first Streamlit command in the script).
st.set_page_config(page_title=APP_TITLE, page_icon="📦", layout="wide",
                   initial_sidebar_state="expanded")

# 2. Create the database tables if they do not exist yet.
db.init_db()

# 3. Navigation. Each entry is a function from a tab module; Streamlit shows
#    them as links in the sidebar and runs the one the user clicks. url_path is
#    given explicitly because every tab function is called render().
pages = st.navigation(
    {
        "CRM": [
            st.Page(dashboard.render, title="Dashboard", icon="📊", url_path="dashboard", default=True),
            st.Page(leads.render, title="Leads", icon="👥", url_path="leads"),
            st.Page(lead_form.render, title="Add / Edit Lead", icon="➕", url_path="lead-form"),
            st.Page(followups.render, title="Follow-ups", icon="⏰", url_path="followups"),
        ],
    }
)
pages.run()

# Extra sidebar tools (shown under the navigation) --------------------------
with st.sidebar:
    st.divider()
    total = db.count_leads()
    st.caption(f"{total} lead(s) in {db.DB_PATH.name}")

    with st.expander("🧪 Sample data", expanded=(total == 0)):
        if db.is_sample_loaded():
            st.info("The 10 sample leads are already loaded.")
        else:
            confirm = st.checkbox("Add 10 fictional leads (with history and follow-ups)")
            if st.button("Load sample data", disabled=not confirm, width="stretch"):
                added = load_sample_data()
                set_flash(f"{added} sample leads loaded. They are fictional — delete them any time.", "info")
                st.rerun()

    with st.expander("💾 Backup"):
        st.caption("One click downloads a zip with leads.csv and activities.csv — everything in the app.")
        st.download_button(
            "⬇️ Download backup (.zip)",
            data=db.export_backup_zip(),
            file_name=f"crm_backup_{date.today().isoformat()}.zip",
            mime="application/zip",
            width="stretch",
        )

    st.caption("All data stays on this computer in crm.db. Nothing is sent anywhere.")
