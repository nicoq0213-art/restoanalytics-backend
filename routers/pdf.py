from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import date, timedelta
from typing import Optional
import io
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, HRFlowable
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from database import get_db
import models
import auth as auth_utils

router = APIRouter(prefix="/pdf", tags=["pdf"])

AQUA = colors.HexColor("#017a72")
AQUA_LIGHT = colors.HexColor("#01b8a8")
NEON = colors.HexColor("#00ffea")
BG = colors.HexColor("#f2fafa")


def _build_pdf(db: Session, desde: date, hasta: date) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=2*cm, rightMargin=2*cm, topMargin=2*cm, bottomMargin=2*cm)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle("title", fontSize=22, textColor=AQUA, alignment=TA_CENTER, spaceAfter=6, fontName="Helvetica-Bold")
    subtitle_style = ParagraphStyle("subtitle", fontSize=11, textColor=colors.HexColor("#64748b"), alignment=TA_CENTER, spaceAfter=20)
    section_style = ParagraphStyle("section", fontSize=13, textColor=AQUA, spaceAfter=8, spaceBefore=14, fontName="Helvetica-Bold")
    normal = styles["Normal"]

    elements = []

    # Header
    elements.append(Paragraph("Resto Analytics", title_style))
    elements.append(Paragraph(f"Informe del período: {desde.strftime('%d/%m/%Y')} — {hasta.strftime('%d/%m/%Y')}", subtitle_style))
    elements.append(HRFlowable(width="100%", thickness=2, color=AQUA))
    elements.append(Spacer(1, 14))

    # --- Ventas ---
    ventas = db.query(models.Venta).filter(models.Venta.fecha >= desde, models.Venta.fecha <= hasta).all()
    total_venta = sum(v.producto.precio_venta * v.cantidad for v in ventas)
    total_unidades = sum(v.cantidad for v in ventas)

    elements.append(Paragraph("Resumen de Ventas", section_style))
    data_ventas = [["Métrica", "Valor"]]
    data_ventas.append(["Total facturado", f"${total_venta:,.2f}"])
    data_ventas.append(["Unidades vendidas", str(total_unidades)])
    data_ventas.append(["Días con ventas", str(len(set(v.fecha for v in ventas)))])

    t = Table(data_ventas, colWidths=[10*cm, 6*cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), AQUA),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(t)
    elements.append(Spacer(1, 10))

    # --- Top productos ---
    por_producto = {}
    for v in ventas:
        n = v.producto.nombre
        por_producto[n] = por_producto.get(n, 0) + v.cantidad
    top = sorted(por_producto.items(), key=lambda x: x[1], reverse=True)[:6]

    elements.append(Paragraph("Top Productos", section_style))
    data_top = [["Producto", "Unidades"]]
    for nombre, cant in top:
        data_top.append([nombre, str(cant)])
    t2 = Table(data_top, colWidths=[12*cm, 4*cm])
    t2.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), AQUA_LIGHT),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(t2)
    elements.append(Spacer(1, 10))

    # --- Stock crítico ---
    stock_critico = db.query(models.Ingrediente).filter(
        models.Ingrediente.stock_actual <= models.Ingrediente.umbral_alerta
    ).all()
    elements.append(Paragraph("Stock Crítico", section_style))
    if stock_critico:
        data_stock = [["Ingrediente", "Stock actual", "Umbral", "Unidad"]]
        for ing in stock_critico:
            data_stock.append([ing.nombre, str(ing.stock_actual), str(ing.umbral_alerta), ing.unidad])
        t3 = Table(data_stock, colWidths=[7*cm, 3*cm, 3*cm, 3*cm])
        t3.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#991b1b")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#fee2e2"), colors.white]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("PADDING", (0, 0), (-1, -1), 6),
        ]))
        elements.append(t3)
    else:
        elements.append(Paragraph("Sin alertas de stock critico.", normal))
    elements.append(Spacer(1, 10))

    # --- Rentabilidad ---
    margen_total = 0.0
    for v in ventas:
        costo = sum(r.cantidad * r.ingrediente.precio_promedio_compra for r in v.producto.recetas)
        margen_total += (v.producto.precio_venta - costo) * v.cantidad

    gastos = db.query(func.sum(models.Gasto.monto)).filter(
        models.Gasto.fecha >= desde, models.Gasto.fecha <= hasta
    ).scalar() or 0.0
    resultado_neto = margen_total - gastos

    elements.append(Paragraph("Rentabilidad", section_style))
    data_rent = [["Concepto", "Monto"]]
    data_rent.append(["Ingresos totales", f"${total_venta:,.2f}"])
    data_rent.append(["Margen bruto", f"${margen_total:,.2f}"])
    data_rent.append(["Gastos operativos", f"${gastos:,.2f}"])
    data_rent.append(["Resultado neto", f"${resultado_neto:,.2f}"])
    t4 = Table(data_rent, colWidths=[10*cm, 6*cm])
    t4.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), AQUA),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 4), (1, 4), "Helvetica-Bold"),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(t4)
    elements.append(Spacer(1, 10))

    # --- Caja ---
    cajas = db.query(models.CajaDiaria).filter(
        models.CajaDiaria.fecha >= desde, models.CajaDiaria.fecha <= hasta
    ).all()
    if cajas:
        elements.append(Paragraph("Resultado de Caja", section_style))
        data_caja = [["Fecha", "Efectivo", "Tarjeta", "Sistema", "Diferencia"]]
        for c in cajas:
            diff_color = "red" if c.diferencia < 0 else "black"
            data_caja.append([
                c.fecha.strftime("%d/%m/%Y"),
                f"${c.efectivo:,.2f}",
                f"${c.tarjeta:,.2f}",
                f"${c.total_sistema:,.2f}",
                f"${c.diferencia:,.2f}",
            ])
        t5 = Table(data_caja, colWidths=[3*cm, 3*cm, 3*cm, 3*cm, 4*cm])
        t5.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), AQUA),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]))
        elements.append(t5)

    elements.append(Spacer(1, 20))
    elements.append(HRFlowable(width="100%", thickness=1, color=AQUA_LIGHT))
    elements.append(Paragraph(f"Generado por Resto Analytics — {date.today().strftime('%d/%m/%Y')}", subtitle_style))

    doc.build(elements)
    buffer.seek(0)
    return buffer.read()


@router.get("/informe")
def generar_informe(
    periodo: str = "dia",
    fecha: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.get_current_user),
):
    hoy = fecha or date.today()
    if periodo == "dia":
        desde = hoy
        hasta = hoy
    elif periodo == "semana":
        desde = hoy - timedelta(days=6)
        hasta = hoy
    else:
        desde = hoy.replace(day=1)
        hasta = hoy

    pdf_bytes = _build_pdf(db, desde, hasta)
    filename = f"informe_{periodo}_{desde}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
