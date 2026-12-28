"""Generate fictional sample applications (PDFs) and their expected outcomes (data/testset.json).

Every document is clearly marked as a fictional sample. Companies, people, licence numbers and the
issuing bodies are invented. Run:  python scripts/generate_samples.py
"""
import json
import shutil
from copy import deepcopy
from pathlib import Path

from reportlab.lib.colors import Color, HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent.parent
APPS = ROOT / "data" / "applications"

BASE = {
    "company": "Falcon Story Media FZ-LLC", "licence": "DEMO-TL-104233", "manager": "Priya Nair",
    "activity": "Digital content production", "emirate": "Abu Dhabi", "app_date": "2026-12-20",
    "expiry": "2027-09-30", "activities": "Media production; Digital content production; Advertising",
    "lease_end": "2027-12-31", "lease_tenant": None, "letter_manager": None, "letter_company": None,
    "decl_company": None, "decl_signed": "Yes", "decl_date": "2026-12-15", "form_licence": None,
    "licence_on_licence": None, "omit": [],
}

SCENARIOS = [
    ("APP-001", "Clean application", "Auto-approve", {}),
    ("APP-002", "Clean application (Dubai)", "Auto-approve",
     {"company": "Blue Dune Studios LLC", "licence": "DEMO-TL-220871", "manager": "Omar Haddad", "emirate": "Dubai"}),
    ("APP-003", "Clean application (Sharjah)", "Auto-approve",
     {"company": "Pearl Wave Publishing LLC", "licence": "DEMO-TL-318045", "manager": "Sara Thomas", "emirate": "Sharjah",
      "activities": "Publishing; Advertising"}),
    ("APP-004", "Trade licence expired", "Request correction", {"expiry": "2026-11-30"}),
    ("APP-005", "Different company on the office lease", "Request correction", {"lease_tenant": "Golden Sands Trading LLC"}),
    ("APP-006", "Office lease missing", "Request missing documents", {"omit": ["office_lease"]}),
    ("APP-007", "Content declaration missing", "Request missing documents", {"omit": ["content_declaration"]}),
    ("APP-008", "Licence expiry date misread by OCR", "Human review", {"expiry_printed": "2O27-O9-3O"}),
    ("APP-009", "Office lease ends too soon", "Request correction", {"lease_end": "2027-03-15"}),
    ("APP-010", "No media activity on the licence", "Request correction", {"activities": "General trading"}),
    ("APP-011", "Declaration not signed", "Request correction", {"decl_signed": "No"}),
    ("APP-012", "Manager name written differently", "Human review", {"letter_manager": "Priya N. Nair"}),
    ("APP-013", "Near-match company name on the declaration", "Human review", {"decl_company": "Falcon Stories Media FZ-LLC"}),
    ("APP-014", "Licence number mistyped on the form", "Request correction", {"form_licence": "DEMO-TL-104283"}),
    ("APP-015", "Clean application (Abu Dhabi)", "Auto-approve",
     {"company": "Oasis Frame Productions FZ-LLC", "licence": "DEMO-TL-411502", "manager": "Ravi Menon",
      "activities": "Broadcasting; Media production"}),
    ("APP-016", "Licence number misread by OCR", "Human review", {"licence_on_licence": "DEMO-TL-1O4233"}),
]

NAVY = HexColor("#1F3864")


def page(path: Path, issuer: str, title: str, fields: list[tuple[str, str]], body: list[str]):
    c = canvas.Canvas(str(path), pagesize=A4)
    w, h = A4
    c.saveState()
    c.setFillColor(Color(0.85, 0.85, 0.85))
    c.setFont("Helvetica-Bold", 90)
    c.translate(w / 2, h / 2)
    c.rotate(35)
    c.drawCentredString(0, 0, "SAMPLE")
    c.restoreState()
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(60, h - 60, issuer)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(60, h - 90, title)
    c.setFillColor(HexColor("#000000"))
    c.setFont("Helvetica", 11)
    y = h - 130
    for label, value in fields:
        c.drawString(60, y, f"{label}: {value}")
        y -= 22
    y -= 10
    for line in body:
        c.drawString(60, y, line)
        y -= 16
    c.setFont("Helvetica-Oblique", 9)
    c.setFillColor(HexColor("#666666"))
    c.drawString(60, 50, "SAMPLE - FICTIONAL DOCUMENT CREATED FOR A SOFTWARE DEMO. NOT VALID FOR ANY PURPOSE.")
    c.save()


def build(app_dir: Path, s: dict):
    app_dir.mkdir(parents=True, exist_ok=True)
    auth = "DEMO MEDIA AUTHORITY (FICTIONAL)"
    if "application_form" not in s["omit"]:
        page(app_dir / "01_application_form.pdf", auth, "MEDIA ACTIVITY PERMIT - APPLICATION FORM", [
            ("Company name", s["company"]), ("Trade licence number", s["form_licence"] or s["licence"]),
            ("Appointed manager", s["manager"]), ("Requested activity", s["activity"]),
            ("Emirate", s["emirate"]), ("Application date", s["app_date"]),
        ], ["The applicant requests a Media Activity Permit for the activity above."])
    if "trade_licence" not in s["omit"]:
        page(app_dir / "02_trade_licence.pdf", "DEMO ECONOMIC DEPARTMENT (FICTIONAL)", "TRADE LICENCE", [
            ("Company name", s["company"]), ("Licence number", s["licence_on_licence"] or s["licence"]),
            ("Licensed activities", s["activities"]), ("Expiry date", s.get("expiry_printed") or s["expiry"]),
            ("Emirate", s["emirate"]),
        ], ["This licence must be displayed at the registered premises."])
    if "office_lease" not in s["omit"]:
        page(app_dir / "03_office_lease.pdf", "DEMO PROPERTY REGISTRY (FICTIONAL)", "OFFICE LEASE - TENANCY CONTRACT", [
            ("Tenant", s["lease_tenant"] or s["company"]), ("Premises", "Office 1204, Example Tower"),
            ("Emirate", s["emirate"]), ("Lease start date", "2026-01-01"), ("Lease end date", s["lease_end"]),
        ], ["The tenant may use the premises as an office for its licensed activities."])
    if "manager_appointment" not in s["omit"]:
        page(app_dir / "04_manager_appointment.pdf", s["company"].upper(), "MANAGER APPOINTMENT LETTER", [
            ("Company name", s["letter_company"] or s["company"]), ("Appointed manager", s["letter_manager"] or s["manager"]),
            ("Date", "2026-11-02"),
        ], ["The company appoints the person above as manager responsible for its media activity."])
    if "content_declaration" not in s["omit"]:
        page(app_dir / "05_content_declaration.pdf", auth, "CONTENT POLICY DECLARATION", [
            ("Company name", s["decl_company"] or s["company"]), ("Signed by", s["manager"]),
            ("Signature date", s["decl_date"]), ("Signature present", s["decl_signed"]),
        ], ["The company declares that its content will follow the applicable media content standards."])


def main():
    tmp = APPS.with_name("applications.tmp")
    if tmp.exists():
        shutil.rmtree(tmp)
    labels = {}
    for app_id, scenario, expected, changes in SCENARIOS:
        s = deepcopy(BASE)
        s.update(changes)
        build(tmp / app_id, s)
        labels[app_id] = {"scenario": scenario, "expected": expected}
    (tmp / ".complete").write_text("ok\n")
    if APPS.exists():
        shutil.rmtree(APPS)
    tmp.rename(APPS)  # swap in only when every file is written
    (ROOT / "data" / "testset.json").write_text(json.dumps(labels, indent=2))
    print(f"Generated {len(SCENARIOS)} applications in {APPS}")


if __name__ == "__main__":
    main()
