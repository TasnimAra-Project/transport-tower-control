import io
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from datetime import datetime

def pdf_summary(title: str, bullets: list[str]) -> bytes:
    bio = io.BytesIO()
    c = canvas.Canvas(bio, pagesize=letter)
    w, h = letter

    c.setFont("Helvetica-Bold", 16)
    c.drawString(40, h - 60, title)

    c.setFont("Helvetica", 10)
    c.drawString(40, h - 80, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")

    y = h - 120
    c.setFont("Helvetica", 11)
    for b in bullets[:18]:
        c.drawString(50, y, f"• {b[:110]}")
        y -= 18
        if y < 60:
            c.showPage()
            y = h - 60
            c.setFont("Helvetica", 11)

    c.showPage()
    c.save()
    bio.seek(0)
    return bio.read()

def carrier_one_pager(carrier_name: str, fields: dict) -> bytes:
    bullets = []
    for k, v in fields.items():
        bullets.append(f"{k}: {v}")
    return pdf_summary(f"Carrier Summary — {carrier_name}", bullets)
