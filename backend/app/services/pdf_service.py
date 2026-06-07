from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def export_plan_pdf(plan, export_path: Path) -> Path:
    export_path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(export_path), pagesize=A4)
    width, height = A4
    y = height - 48
    c.setFont("Helvetica-Bold", 16)
    c.drawString(42, y, f"Packing Plan: {plan.name}")
    y -= 30
    c.setFont("Helvetica", 10)
    c.drawString(42, y, f"Container: {plan.container.code}  Utilization: {plan.utilization:.2f}%  Weight: {plan.total_weight:.2f} kg")
    y -= 28
    c.setFont("Helvetica-Bold", 9)
    c.drawString(42, y, "Step")
    c.drawString(80, y, "SKU")
    c.drawString(160, y, "Instance")
    c.drawString(260, y, "Position")
    c.drawString(400, y, "Size")
    y -= 16
    c.setFont("Helvetica", 8)
    for p in sorted(plan.placements, key=lambda x: x.step):
        if y < 60:
            c.showPage()
            y = height - 48
            c.setFont("Helvetica", 8)
        c.drawString(42, y, str(p.step))
        c.drawString(80, y, p.sku[:16])
        c.drawString(160, y, p.instance_id[:20])
        c.drawString(260, y, f"{p.x:.0f},{p.y:.0f},{p.z:.0f}")
        c.drawString(400, y, f"{p.width:.0f}x{p.depth:.0f}x{p.height:.0f}")
        y -= 14
    c.save()
    return export_path
