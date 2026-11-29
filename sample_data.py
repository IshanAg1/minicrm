"""
sample_data.py — 10 fictional leads so you can test every screen at once.

Everything here is made up: companies, people, emails, phone numbers. The
emails and websites use the reserved '.example' domain on purpose.

The leads are spread across the whole pipeline and their dates are computed
*relative to today*, so right after loading you already have an overdue
follow-up, one due today, a funnel, a country chart and so on.

Load them from the sidebar ("Sample data"). It only loads once.
"""

from __future__ import annotations

from datetime import date, timedelta

import db
from constants import STAGES

TODAY = date.today()


def days_ago(n: int) -> str:
    """ISO date of n days before today."""
    return (TODAY - timedelta(days=n)).isoformat()


def days_ahead(n: int) -> str:
    """ISO date of n days after today."""
    return (TODAY + timedelta(days=n)).isoformat()


# Private keys starting with "_" are only used to build the history and are
# removed before the lead is saved: _created_ago / _last_ago = days before today.
SAMPLE_LEADS: list[dict] = [
    {
        "company_name": "Cape Saree Wholesalers (Pty) Ltd",
        "contact_person": "Fatima Desai",
        "role": "Purchasing Manager",
        "country": "South Africa",
        "city": "Cape Town",
        "email": "fatima@capesaree.example",
        "phone": "+27 21 555 0142",
        "website": "https://www.capesaree.example",
        "source": "Volza",
        "product_interest": "Taffeta salwar fabrics, polyester sarees",
        "est_order_meters": 15000,
        "current_supplier": "Surat trader via a Dubai agent",
        "stage": "Negotiation",
        "lead_score": 75,
        "approved_by_mumbai_office": "Yes",
        "verified": "Yes",
        "payment_terms": "30% advance, 70% against BL copy",
        "notes": "Wants 3 designs in the first container. Asked for FOB Nhava Sheva price.",
        "created_date": days_ago(40),
        "last_contacted_date": days_ago(3),
        "next_followup_date": days_ago(0),  # due today
        "_created_ago": 40,
        "_last_ago": 3,
    },
    {
        "company_name": "Durban Textile Importers CC",
        "contact_person": "Thabo Mokoena",
        "role": "Owner",
        "country": "South Africa",
        "city": "Durban",
        "email": "thabo@durbantextile.example",
        "phone": "+27 31 555 0198",
        "website": "",
        "source": "Seair",
        "product_interest": "Banarasi-style sarees, georgette dress materials",
        "est_order_meters": 12000,
        "current_supplier": "",
        "stage": "Contacted",
        "lead_score": 55,
        "approved_by_mumbai_office": "Yes",
        "verified": "Yes",
        "payment_terms": "",
        "notes": "Sent WhatsApp intro, no reply yet. Try a call this week.",
        "created_date": days_ago(20),
        "last_contacted_date": days_ago(9),
        "next_followup_date": days_ago(2),  # overdue by 2 days
        "_created_ago": 20,
        "_last_ago": 9,
    },
    {
        "company_name": "Johannesburg Women's Wear Wholesalers",
        "contact_person": "Priya Naidoo",
        "role": "Head of Buying",
        "country": "South Africa",
        "city": "Johannesburg",
        "email": "buying@jhbww.example",
        "phone": "+27 11 555 0177",
        "website": "https://www.jhbww.example",
        "source": "Referral",
        "product_interest": "Salwar suit fabrics, taffeta-based women's wear",
        "est_order_meters": 18000,
        "current_supplier": "A Gujarati exporter in Ahmedabad",
        "stage": "Replied",
        "lead_score": 60,
        "approved_by_mumbai_office": "Yes",
        "verified": "No",
        "payment_terms": "",
        "notes": "Referred by our clearing agent. Wants a catalogue and price range first.",
        "created_date": days_ago(30),
        "last_contacted_date": days_ago(5),
        "next_followup_date": days_ahead(3),
        "_created_ago": 30,
        "_last_ago": 5,
    },
    {
        "company_name": "Mogadishu Garments Traders",
        "contact_person": "Ahmed Hassan",
        "role": "Director",
        "country": "Somalia",
        "city": "Mogadishu",
        "email": "ahmed@mogarments.example",
        "phone": "+252 61 555 0123",
        "website": "",
        "source": "IndiaMART",
        "product_interest": "Polyester sarees, mixed wholesale lots",
        "est_order_meters": 20000,
        "current_supplier": "",
        "stage": "Samples Sent",
        "lead_score": 70,
        "approved_by_mumbai_office": "Yes",
        "verified": "Yes",
        "payment_terms": "50% advance, 50% before shipment",
        "notes": "Samples couriered on 12-Nov. He buys 2 containers before Ramadan.",
        "created_date": days_ago(35),
        "last_contacted_date": days_ago(7),
        "next_followup_date": days_ahead(1),
        "_created_ago": 35,
        "_last_ago": 7,
    },
    {
        "company_name": "Hargeisa Fabric House",
        "contact_person": "Safia Omar",
        "role": "Purchasing Officer",
        "country": "Somalia",
        "city": "Hargeisa",
        "email": "safia@hargeisafabric.example",
        "phone": "+252 63 555 0456",
        "website": "",
        "source": "Volza",
        "product_interest": "Taffeta-based women's wear",
        "est_order_meters": 10000,
        "current_supplier": "Imports from China through Dubai",
        "stage": "Approved",
        "lead_score": 45,
        "approved_by_mumbai_office": "Yes",
        "verified": "No",
        "payment_terms": "",
        "notes": "Mumbai office approved. First WhatsApp message still to send.",
        "created_date": days_ago(12),
        "last_contacted_date": "",
        "next_followup_date": days_ago(0),  # first contact due today
        "_created_ago": 12,
        "_last_ago": 11,
    },
    {
        "company_name": "Bossaso Textile Import",
        "contact_person": "Yusuf Ismail",
        "role": "Owner",
        "country": "Somalia",
        "city": "Bossaso",
        "email": "",
        "phone": "+252 90 555 0789",
        "website": "",
        "source": "Trade fair",
        "product_interest": "Sarees, salwar materials",
        "est_order_meters": 10000,
        "current_supplier": "",
        "stage": "New",
        "lead_score": 20,
        "approved_by_mumbai_office": "Pending",
        "verified": "No",
        "payment_terms": "",
        "notes": "Met at the Mumbai trade fair, took a card. Needs Mumbai approval before contact.",
        "created_date": days_ago(5),
        "last_contacted_date": "",
        "next_followup_date": "",
        "_created_ago": 5,
        "_last_ago": 4,
    },
    {
        "company_name": "NJ Saree Distributors Inc.",
        "contact_person": "Rachel Cohen",
        "role": "Import Manager",
        "country": "United States",
        "city": "New Jersey",
        "email": "rachel@njsaree.example",
        "phone": "+1 201 555 0144",
        "website": "https://www.njsaree.example",
        "source": "LinkedIn",
        "product_interest": "Designer sarees for ethnic-wear boutiques",
        "est_order_meters": 8000,
        "current_supplier": "",
        "stage": "Researched",
        "lead_score": 30,
        "approved_by_mumbai_office": "Pending",
        "verified": "Yes",
        "payment_terms": "",
        "notes": "Website and LinkedIn checked. Smaller quantities but higher margin. Approval pending.",
        "created_date": days_ago(8),
        "last_contacted_date": "",
        "next_followup_date": days_ahead(10),
        "_created_ago": 8,
        "_last_ago": 6,
    },
    {
        "company_name": "Nairobi East Africa Fabric Mart",
        "contact_person": "Grace Wanjiku",
        "role": "Procurement Lead",
        "country": "Kenya",
        "city": "Nairobi",
        "email": "grace@eastafricafabric.example",
        "phone": "+254 71 555 0321",
        "website": "",
        "source": "Seair",
        "product_interest": "Salwar fabrics",
        "est_order_meters": 10000,
        "current_supplier": "Chinese supplier",
        "stage": "Lost",
        "lead_score": 10,
        "approved_by_mumbai_office": "Yes",
        "verified": "Yes",
        "payment_terms": "",
        "lost_reason": "Chose a Chinese supplier on price; may revisit next year.",
        "notes": "Good contact, keep for next season.",
        "created_date": days_ago(60),
        "last_contacted_date": days_ago(15),
        "next_followup_date": "",
        "_created_ago": 60,
        "_last_ago": 15,
    },
    {
        "company_name": "Gqeberha Ethnic Wear Wholesalers",
        "contact_person": "Sipho Dlamini",
        "role": "Buyer",
        "country": "South Africa",
        "city": "Gqeberha",
        "email": "sipho@gqeberhaethnic.example",
        "phone": "+27 41 555 0165",
        "website": "",
        "source": "IndiaMART",
        "product_interest": "Sarees, taffeta dress materials",
        "est_order_meters": 12000,
        "current_supplier": "",
        "stage": "Order Won",
        "lead_score": 90,
        "approved_by_mumbai_office": "Yes",
        "verified": "Yes",
        "payment_terms": "LC at sight",
        "notes": "PO received. 1 x 40ft container, FOB Nhava Sheva.",
        "created_date": days_ago(70),
        "last_contacted_date": days_ago(2),
        "next_followup_date": "",
        "_created_ago": 70,
        "_last_ago": 2,
    },
    {
        "company_name": "Maputo Textiles Lda",
        "contact_person": "Carlos Mabjaia",
        "role": "Purchasing Manager",
        "country": "Mozambique",
        "city": "Maputo",
        "email": "carlos@maputotextiles.example",
        "phone": "+258 84 555 0233",
        "website": "",
        "source": "Trade fair",
        "product_interest": "Taffeta women's wear, sarees",
        "est_order_meters": 10000,
        "current_supplier": "",
        "stage": "Contacted",
        "lead_score": 50,
        "approved_by_mumbai_office": "Yes",
        "verified": "No",
        "payment_terms": "",
        "notes": "Replied to the first email asking for a price list.",
        "created_date": days_ago(15),
        "last_contacted_date": days_ago(1),
        "next_followup_date": days_ahead(6),
        "_created_ago": 15,
        "_last_ago": 1,
    },
]

# Extra dated notes per lead: (company name, note, days before today).
SAMPLE_NOTES: list[tuple[str, str, int]] = [
    ("Cape Saree Wholesalers (Pty) Ltd",
     "Called Fatima — interested in 2 x 40ft containers per quarter.", 25),
    ("Cape Saree Wholesalers (Pty) Ltd",
     "Sent FOB price sheet for 6 taffeta qualities.", 12),
    ("Cape Saree Wholesalers (Pty) Ltd",
     "Negotiating 3% on the first container; she wants a 60-day credit, we offered 30.", 3),
    ("Johannesburg Women's Wear Wholesalers",
     "Emailed the catalogue PDF and asked for their target price per meter.", 5),
    ("Mogadishu Garments Traders",
     "Samples dispatched by courier, tracking shared on WhatsApp.", 14),
    ("Mogadishu Garments Traders",
     "He confirmed receiving samples; quality feedback expected next week.", 7),
    ("NJ Saree Distributors Inc.",
     "LinkedIn shows 12 employees, imports from India already (Volza record).", 6),
    ("Gqeberha Ethnic Wear Wholesalers",
     "LC opened through their bank, copy received.", 2),
]


def _stage_history(stage: str, created_ago: int, last_ago: int) -> list[tuple[str, str, str]]:
    """Build the activity rows that take a lead from 'New' to `stage`.

    Each stage change is dated between the creation date and the last contact
    date so the timeline looks believable. Returns (type, detail, timestamp).
    """
    target = STAGES.index(stage)
    if target == 0:
        return []
    last_ago = min(last_ago, created_ago)
    rows = []
    for step in range(1, target + 1):
        # step 1 is close to the creation date, the last step is on the last-contact date
        offset = int((created_ago - last_ago) * (target - step) / target)
        when = f"{days_ago(last_ago + offset)} 11:00"
        rows.append(("stage_change", f"Stage: {STAGES[step - 1]} → {STAGES[step]}", when))
    return rows


def load_sample_data() -> int:
    """Insert the 10 sample leads and their history. Returns how many were added
    (0 if the sample data was already loaded before)."""
    if db.is_sample_loaded():
        return 0

    added = 0
    for raw in SAMPLE_LEADS:
        lead = {key: value for key, value in raw.items() if not key.startswith("_")}
        lead_id = db.insert_lead(lead, log_created=False)
        db.add_activity(lead_id, "created", "Lead created in stage 'New'. (sample data)",
                        when=f"{lead['created_date']} 10:00")
        for activity_type, detail, when in _stage_history(lead["stage"], raw["_created_ago"], raw["_last_ago"]):
            db.add_activity(lead_id, activity_type, f"{detail} (sample data)", when)
        for company, note, ago in SAMPLE_NOTES:
            if company == lead["company_name"]:
                db.add_activity(lead_id, "note", note, when=f"{days_ago(ago)} 15:30")
        added += 1

    db.set_setting("sample_loaded", "1")
    return added
