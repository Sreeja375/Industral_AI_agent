"""
IndustrialBrain AI — Synthetic Sample Data Generator
Generates realistic industrial documents for testing and hackathon demo.
"""

import os
import random
from datetime import datetime, timedelta
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from reportlab.lib.colors import HexColor

# ── Configuration ──
OUTPUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "uploads"))
os.makedirs(OUTPUT_DIR, exist_ok=True)


EQUIPMENT = [
    {"id": "P-101", "name": "Centrifugal Feed Pump", "type": "Pump", "dept": "Operations"},
    {"id": "P-102", "name": "Standby Feed Pump", "type": "Pump", "dept": "Operations"},
    {"id": "B-301", "name": "High Pressure Boiler", "type": "Boiler", "dept": "Utilities"},
    {"id": "HX-205", "name": "Heat Exchanger", "type": "Exchanger", "dept": "Process"},
    {"id": "T-402", "name": "Storage Tank", "type": "Tank", "dept": "Logistics"},
    {"id": "C-101", "name": "Gas Compressor", "type": "Compressor", "dept": "Gas Plant"},
]

FAILURES = [
    "Bearing Failure", "Mechanical Seal Leak", "Impeller Erosion",
    "High Vibration", "Overheating", "Cavitation", "Tube Rupture",
    "Valve Passing", "Motor Winding Short", "Corrosion"
]

ENGINEERS = ["Rajesh Kumar", "Anjali Sharma", "John Smith", "David Lee", "Priya Singh"]


# ── Utilities ──

def random_date(start_days_ago=365):
    d = datetime.now() - timedelta(days=random.randint(0, start_days_ago))
    return d.strftime("%Y-%m-%d")


def create_pdf(filename, title, content_lines):
    path = os.path.join(OUTPUT_DIR, filename)
    c = canvas.Canvas(path, pagesize=letter)
    width, height = letter
    
    # Header
    c.setFont("Helvetica-Bold", 18)
    c.setFillColor(HexColor("#1e3a8a"))
    c.drawString(50, height - 50, "IndustrialBrain Corp - Enterprise Asset Management")
    
    c.setLineWidth(2)
    c.line(50, height - 60, width - 50, height - 60)
    
    # Title
    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(HexColor("#000000"))
    c.drawString(50, height - 90, title)
    
    # Content
    c.setFont("Helvetica", 11)
    y_pos = height - 130
    for line in content_lines:
        if y_pos < 50:
            c.showPage()
            c.setFont("Helvetica", 11)
            y_pos = height - 50
            
        c.drawString(50, y_pos, line)
        y_pos -= 18
        
    c.save()
    print(f"Generated: {filename}")


# ── Generators ──

def generate_maintenance_report(index):
    eq = random.choice(EQUIPMENT)
    failure = random.choice(FAILURES)
    eng = random.choice(ENGINEERS)
    date = random_date(180)
    
    filename = f"Maint_Report_{eq['id']}_{date}.pdf"
    title = f"Corrective Maintenance Report - {eq['id']}"
    
    lines = [
        f"Date: {date}",
        f"Equipment ID: {eq['id']}",
        f"Equipment Name: {eq['name']}",
        f"Department: {eq['dept']}",
        f"Lead Engineer: {eng}",
        "",
        "1. Problem Description:",
        f"Operator reported abnormal operation of {eq['id']}. Initial inspection",
        f"revealed symptoms consistent with {failure}.",
        "",
        "2. Root Cause Analysis (RCA):",
        f"Upon dismantling {eq['name']}, we observed severe {failure.lower()}.",
        "This was primarily caused by lack of proper lubrication over the past 3 months.",
        "Contributing factors include high ambient temperature and continuous operation.",
        "",
        "3. Corrective Action Taken:",
        f"- Replaced damaged components related to {failure}.",
        "- Flushed and refilled lubrication system.",
        "- Performed alignment checks (Laser alignment).",
        "- Test run completed successfully for 4 hours.",
        "",
        "4. Recommendations & Compliance:",
        "- Increase lubrication frequency from monthly to bi-weekly.",
        "- Adhere to Factory Act Section 21 for fencing during maintenance.",
        "- Update ISO 9001 Maintenance SOP to reflect new frequency."
    ]
    
    create_pdf(filename, title, lines)


def generate_sop(eq_type):
    filename = f"SOP_{eq_type}_Operations.pdf"
    title = f"Standard Operating Procedure: {eq_type}s"
    
    lines = [
        f"Document ID: SOP-OPS-{eq_type[:3].upper()}-001",
        "Revision: 2.1",
        f"Effective Date: {random_date(700)}",
        "",
        "1. Purpose",
        f"To define the safe start-up, operation, and shutdown procedures for {eq_type}s.",
        "",
        "2. Safety & Compliance Regulations",
        "- Operators MUST wear appropriate PPE as per ISO 45001 requirements.",
        "- All procedures must comply with OISD-150 guidelines for rotary equipment.",
        "- Ensure Lockout/Tagout (LOTO) is applied before any maintenance.",
        "",
        "3. Start-up Procedure",
        "3.1 Verify all isolation valves are in correct position.",
        "3.2 Ensure casing is fully primed and vented.",
        "3.3 Check lubrication oil levels.",
        "3.4 Start motor and monitor vibration for 15 minutes.",
        "",
        "4. Common Failures & Troubleshooting",
        "- High Vibration: Check alignment, inspect for Bearing Failure.",
        "- Low Flow: Check for Cavitation or blockages.",
        "- Seal Leak: Immediate shutdown required to prevent environmental hazard."
    ]
    
    create_pdf(filename, title, lines)


def generate_compliance_manual():
    filename = "Safety_Compliance_Manual_2026.pdf"
    title = "Plant Safety & Regulatory Compliance Manual"
    
    lines = [
        "1. Factory Act, 1948 Compliance",
        "Section 7A requires all plant machinery to be maintained in a safe condition.",
        "Section 21 mandates secure fencing for all dangerous moving parts.",
        "Section 38 dictates mandatory fire precautions and evacuation drills.",
        "",
        "2. OISD Standards",
        "OISD-116: Fire protection facilities must be tested quarterly.",
        "OISD-163: Process Safety Management (PSM) requires Management of Change (MOC)",
        "for any modifications to process equipment like B-301 or C-101.",
        "",
        "3. ISO Standards",
        "ISO 9001 Clause 8.5: Production and service provision must be controlled.",
        "ISO 45001 Clause 6.1.2: Hazard identification and risk assessment must be",
        "documented for all routine and non-routine activities."
    ]
    
    create_pdf(filename, title, lines)


if __name__ == "__main__":
    print(f"Generating synthetic industrial documents in {OUTPUT_DIR}...")
    
    # Generate 15 maintenance reports
    for i in range(15):
        generate_maintenance_report(i)
        
    # Generate SOPs
    generate_sop("Pump")
    generate_sop("Compressor")
    generate_sop("Boiler")
    
    # Generate Compliance Manual
    generate_compliance_manual()
    
    print("\nGeneration complete! You can now upload these files to IndustrialBrain AI.")
