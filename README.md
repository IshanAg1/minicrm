# 🧵 Export Lead CRM — Phase 1

A local, single-user CRM for a textile export business (sarees, taffeta women's
wear, full-container orders). It tracks buyers from first contact to order,
built with **Python + Streamlit + SQLite**. No paid services, no cloud
accounts needed — all data stays in one file, `crm.db`, on your own computer.

This repository contains **Phase 1 (core CRM)**. Later phases will add CSV
import & scoring, a quotation calculator, outreach templates, and market
research.

---

## ✨ What Phase 1 gives you

| Tab | What it does |
|---|---|
| **📊 Dashboard** | Funnel of leads per stage, leads by country, follow-ups due today/overdue, expected order volume (meters × win probability), leads contacted this week |
| **👥 Leads** | Searchable, filterable, sortable table (country / stage / approval / source), quick stage change, dated notes, full activity timeline per lead |
| **➕ Add / Edit Lead** | One form for all 22 lead fields with validation, edit mode with change history, delete with confirmation |
| **⏰ Follow-ups** | Overdue / due-today / next-7-days views with one-click **"Mark done"** (sets last-contacted = today and schedules the next follow-up in N days) |

Extras: 10 fictional sample leads (one click in the sidebar), one-click ZIP
backup of all data, CSV export of the filtered leads table.

Every stage change, note, field edit, and completed follow-up is written to an
append-only `activities` table — that is the lead's activity timeline, so
nothing in the history is ever overwritten.

---

## 🚀 Run it on your own computer (recommended)

1. Install **Python 3.10+** from [python.org](https://www.python.org)
   (on Windows, tick **"Add Python to PATH"** during installation).
2. Open a terminal inside this folder.
3. Install the three libraries (once):

   ```
   pip install -r requirements.txt
   ```

4. Start the app:

   ```
   streamlit run app.py
   ```

   A browser tab opens at `http://localhost:8501`. Press `Ctrl+C` in the
   terminal to stop. (If `streamlit` is not found: `python -m streamlit run app.py`.)

### First test drive (5 minutes)

1. In the sidebar open **🧪 Sample data**, tick the confirmation and click
   **Load sample data** — 10 fictional leads appear across all stages.
2. **Dashboard** — check the funnel, the country chart and the red overdue number.
3. **Leads** — type `durban` in Search, try the filters, click a table row:
   change its stage, add a dated note, open the activity timeline.
4. **Add / Edit Lead** — try saving with an empty company name (validation),
   then save a real lead; switch to *Edit an existing lead* to see the timeline.
5. **Follow-ups** — press **✅ Mark done** on a lead: last-contacted becomes
   today and the next follow-up moves N days out.

### Where is my data?

Everything lives in **`crm.db`** next to `app.py` (SQLite — one file).

- **Back up**: copy `crm.db`, or use the sidebar **💾 Backup** button
  (downloads a ZIP with `leads.csv` and `activities.csv`).
- **Start fresh**: stop the app and delete `crm.db`.

---

## ☁️ Deploying on Streamlit Community Cloud (optional)

Streamlit Community Cloud deploys apps **from a GitHub repository** — this
repository. Steps:

1. Push this code to GitHub (main branch).
2. Go to [share.streamlit.io](https://share.streamlit.io), sign in with GitHub.
3. **New app** → pick this repository → main file path: **`app.py`** → Deploy.

⚠️ **Important for this app**: Community Cloud containers are **ephemeral** —
`crm.db` is reset whenever the app restarts or sleeps. Treat the cloud copy as
a **demo**; keep your real lead data on your own computer (the app was
designed to be run locally). Restoring from the CSV backup will be added in
Phase 2.

---

## 📁 Project structure (for a Python learner)

```
app.py             entry point: page config, database init, sidebar navigation
constants.py       all lookup tables: stages, sources, form layout, labels
db.py              every SQL query lives here (insert/update/notes/follow-ups/backup)
sample_data.py     10 fictional leads + believable history (for testing)
tabs/
  __init__.py      explains why the folder is `tabs/` and not Streamlit's `pages/`
  components.py    shared UI pieces: date formatting, flash messages, timeline
  dashboard.py     Dashboard tab (metrics + plotly charts)
  leads.py         Leads tab (search/filter/sort + quick actions)
  lead_form.py     Add / Edit Lead tab (one form built from constants.FORM_SECTIONS)
  followups.py     Follow-ups tab (mark done / schedule)
tests/
  test_db.py       18 automatic checks for the database layer
```

**The idea behind the split:** Streamlit re-runs the script on every click, so
the app keeps *data code* (`db.py`), *fixed vocabulary* (`constants.py`) and
*screens* (`tabs/`) separate. A tab never writes SQL; `db.py` never draws
widgets. Changing a stage name or adding a form field is a one-line edit in
`constants.py`.

### Running the tests

```
python -m unittest discover -s tests -v
```

The tests use a temporary database file (via the `CRM_DB_PATH` environment
variable), so they never touch your real `crm.db`.

---

## 🗺️ Roadmap

- **Phase 2** — Lead import (CSV/Excel with column mapping, de-duplication) and
  points-based win probability with editable settings.
- **Phase 3** — FOB quotation calculator (INR/USD, margin, PDF export).
- **Phase 4** — Outreach message templates, samples & orders tracking, buyer checklist.
- **Phase 5** — Market research tab (Trade Map / UN Comtrade CSVs).

---

*Sample leads, people, emails and phone numbers in `sample_data.py` are
fictional (`.example` domains) — safe to delete any time.*
