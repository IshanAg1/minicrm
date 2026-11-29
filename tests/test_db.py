"""
tests/test_db.py — automatic checks for db.py and sample_data.py.

Run from the project folder with:

    python -m unittest discover -s tests -v

The tests use a temporary database file (see CRM_DB_PATH a few lines below),
so your real crm.db is never touched. No extra packages are needed:
unittest is part of Python.
"""

from __future__ import annotations

import io
import os
import sys
import tempfile
import unittest
import zipfile
from datetime import date, timedelta
from pathlib import Path

# Make the project folder importable, then point db.py at a temporary file
# *before* importing it (db.py reads CRM_DB_PATH when it is loaded).
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_handle = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_handle.close()
os.environ["CRM_DB_PATH"] = _handle.name

import db  # noqa: E402
from constants import STAGES, STAGE_PROBABILITY  # noqa: E402


def lead(**overrides) -> dict:
    """A minimal valid lead; pass overrides to change any field."""
    data = {"company_name": "Test Buyer Ltd", "country": "South Africa", "est_order_meters": 12000}
    data.update(overrides)
    return data


class LeadTests(unittest.TestCase):
    def setUp(self) -> None:
        if Path(db.DB_PATH).exists():
            os.remove(db.DB_PATH)
        db.init_db()

    def test_init_creates_tables(self):
        with db.connect() as conn:
            tables = {row["name"] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.assertTrue({"leads", "activities", "app_settings"} <= tables)

    def test_insert_fills_defaults_and_logs_created(self):
        lead_id = db.insert_lead(lead())
        stored = db.get_lead(lead_id)
        self.assertEqual(stored["stage"], "New")
        self.assertEqual(stored["approved_by_mumbai_office"], "Pending")
        self.assertEqual(stored["verified"], "No")
        self.assertEqual(stored["created_date"], date.today().isoformat())
        activities = db.get_activities_df(lead_id)
        self.assertEqual(len(activities), 1)
        self.assertEqual(activities.iloc[0]["activity_type"], "created")

    def test_validation(self):
        self.assertIn("Company name is required.", db.validate_lead({"company_name": "  "}))
        self.assertTrue(any("email" in e.lower() for e in db.validate_lead(lead(email="not-an-email"))))
        self.assertTrue(any("lost reason" in e.lower() for e in db.validate_lead(lead(stage="Lost"))))
        self.assertTrue(any("between 0 and 100" in e for e in db.validate_lead(lead(lead_score=150))))
        self.assertTrue(any("real date" in e for e in db.validate_lead(lead(next_followup_date="tomorrow"))))
        self.assertTrue(any("cannot be negative" in e for e in db.validate_lead(lead(est_order_meters=-5))))
        self.assertTrue(any("whole number" in e for e in db.validate_lead(lead(est_order_meters="lots"))))
        self.assertEqual(db.validate_lead(lead(stage="Lost", lost_reason="Price")), [])
        self.assertEqual(db.validate_lead(lead(email="a@b.co", next_followup_date=date.today())), [])

    def test_update_logs_changes(self):
        lead_id = db.insert_lead(lead())
        changes = db.update_lead(lead_id, {"stage": "Contacted", "city": "Durban",
                                           "company_name": "Test Buyer Ltd"})
        self.assertEqual([c[0] for c in changes], ["city", "stage"])
        activities = db.get_activities_df(lead_id)
        types = set(activities["activity_type"])
        self.assertIn("stage_change", types)
        self.assertIn("updated", types)
        details = " ".join(activities["detail"])
        self.assertIn("Stage: New → Contacted", details)
        self.assertIn("City: — → Durban", details)
        self.assertEqual(db.get_lead(lead_id)["created_date"], date.today().isoformat())

    def test_update_with_identical_values_logs_nothing(self):
        lead_id = db.insert_lead(lead())
        self.assertEqual(db.update_lead(lead_id, {"stage": "New"}), [])
        self.assertEqual(len(db.get_activities_df(lead_id)), 1)

    def test_update_unknown_lead_raises(self):
        with self.assertRaises(ValueError):
            db.update_lead(999, {"stage": "New"})

    def test_delete_cascades_activities(self):
        lead_id = db.insert_lead(lead())
        db.add_note(lead_id, "hello")
        db.delete_lead(lead_id)
        self.assertIsNone(db.get_lead(lead_id))
        self.assertTrue(db.get_activities_df(lead_id).empty)

    def test_add_note_updates_last_contacted_and_ignores_blank(self):
        lead_id = db.insert_lead(lead())
        db.add_note(lead_id, "  Called the buyer  ", contacted=True)
        self.assertEqual(db.get_lead(lead_id)["last_contacted_date"], date.today().isoformat())
        db.add_note(lead_id, "   ")
        self.assertEqual(len(db.get_activities_df(lead_id)), 2)

    def test_win_probability_from_stage(self):
        db.insert_lead(lead(company_name="A", stage="Negotiation"))
        db.insert_lead(lead(company_name="B", stage="Lost"))
        df = db.get_leads_df().set_index("company_name")
        self.assertEqual(int(df.loc["A", "win_probability"]), STAGE_PROBABILITY["Negotiation"])
        self.assertEqual(int(df.loc["B", "win_probability"]), 0)

    def test_empty_database_returns_empty_frames(self):
        self.assertTrue(db.get_leads_df().empty)
        self.assertTrue(db.get_followups_df().empty)
        self.assertTrue(db.get_leads_without_followup_df().empty)
        self.assertEqual(db.count_leads(), 0)


class FollowupTests(unittest.TestCase):
    def setUp(self) -> None:
        if Path(db.DB_PATH).exists():
            os.remove(db.DB_PATH)
        db.init_db()
        today = date.today()
        self.overdue = db.insert_lead(lead(company_name="Overdue",
                                            next_followup_date=(today - timedelta(days=2)).isoformat()))
        self.today = db.insert_lead(lead(company_name="Today", next_followup_date=today.isoformat()))
        self.future = db.insert_lead(lead(company_name="Future",
                                           next_followup_date=(today + timedelta(days=5)).isoformat()))
        self.closed = db.insert_lead(lead(company_name="Closed", stage="Order Won",
                                           next_followup_date=today.isoformat()))
        self.no_date = db.insert_lead(lead(company_name="NoDate"))

    def test_followups_only_open_leads_with_dates(self):
        fu = db.get_followups_df().set_index("company_name")
        self.assertEqual(list(fu.index), ["Overdue", "Today", "Future"])  # most overdue first
        self.assertEqual(int(fu.loc["Overdue", "days_due"]), -2)
        self.assertEqual(int(fu.loc["Today", "days_due"]), 0)
        self.assertEqual(int(fu.loc["Future", "days_due"]), 5)
        self.assertNotIn("Closed", fu.index)

    def test_complete_followup(self):
        next_date = db.complete_followup(self.overdue, 7, note="Spoke to Thabo")
        self.assertEqual(next_date, date.today() + timedelta(days=7))
        stored = db.get_lead(self.overdue)
        self.assertEqual(stored["last_contacted_date"], date.today().isoformat())
        self.assertEqual(stored["next_followup_date"], next_date.isoformat())
        activity = db.get_activities_df(self.overdue).iloc[0]
        self.assertEqual(activity["activity_type"], "followup_done")
        self.assertIn("Spoke to Thabo", activity["detail"])

    def test_schedule_followup_does_not_touch_last_contacted(self):
        db.schedule_followup(self.no_date, 3)
        stored = db.get_lead(self.no_date)
        self.assertEqual(stored["next_followup_date"], (date.today() + timedelta(days=3)).isoformat())
        self.assertEqual(stored["last_contacted_date"], "")

    def test_leads_without_followup(self):
        missing = db.get_leads_without_followup_df()
        self.assertEqual(list(missing["company_name"]), ["NoDate"])


class BackupAndSettingsTests(unittest.TestCase):
    def setUp(self) -> None:
        if Path(db.DB_PATH).exists():
            os.remove(db.DB_PATH)
        db.init_db()

    def test_settings_round_trip(self):
        self.assertFalse(db.is_sample_loaded())
        db.set_setting("sample_loaded", "1")
        self.assertTrue(db.is_sample_loaded())
        db.set_setting("sample_loaded", "0")
        self.assertFalse(db.is_sample_loaded())

    def test_backup_zip_contains_both_tables(self):
        db.insert_lead(lead())
        with zipfile.ZipFile(io.BytesIO(db.export_backup_zip())) as archive:
            self.assertEqual(set(archive.namelist()), {"leads.csv", "activities.csv", "backup_info.txt"})
            leads_csv = archive.read("leads.csv").decode("utf-8")
            activities_csv = archive.read("activities.csv").decode("utf-8")
        self.assertIn("Test Buyer Ltd", leads_csv)
        self.assertIn("created", activities_csv)


class SampleDataTests(unittest.TestCase):
    def setUp(self) -> None:
        if Path(db.DB_PATH).exists():
            os.remove(db.DB_PATH)
        db.init_db()
        from sample_data import load_sample_data
        self.load_sample_data = load_sample_data

    def test_loads_once(self):
        self.assertEqual(self.load_sample_data(), 10)
        self.assertEqual(db.count_leads(), 10)
        self.assertEqual(self.load_sample_data(), 0)
        self.assertEqual(db.count_leads(), 10)

    def test_sample_has_history_and_followups(self):
        self.load_sample_data()
        df = db.get_leads_df()
        stages = set(df["stage"])
        self.assertTrue({"Negotiation", "Order Won", "Lost"} <= stages)
        self.assertTrue(df.loc[df["stage"] == "Lost", "lost_reason"].iloc[0])
        followups = db.get_followups_df()
        self.assertTrue((followups["days_due"] < 0).any())   # one overdue
        self.assertTrue((followups["days_due"] == 0).any())  # due today
        for row in df.itertuples():
            activities = db.get_activities_df(row.id)
            self.assertIn("created", set(activities["activity_type"]))
            self.assertEqual((activities["activity_type"] == "stage_change").sum(), STAGES.index(row.stage))


if __name__ == "__main__":
    unittest.main()
