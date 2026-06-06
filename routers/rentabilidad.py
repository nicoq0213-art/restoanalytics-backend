from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import date, timedelta
from typing import Optional
from database import get_db
import models
import auth as auth_utils

router = APIRouter(prefix="/rentabilidad", tags=["rentabilidad"])


def _calcular_periodo(db: Session, desde: date, hasta: date):
    ventas = db.query(models.Venta).filter(
        models.Venta.fecha >= desde,
        models.Venta.fecha <= hasta,
    ).all()

    por_producto = {}
    for v in ventas:
        pid = v.producto_id
        if pid not in por_producto:
            costo_unitario = sum(
                r.cantidad * r.ingrediente.precio_promedio_compra
                for r in v.producto.recetas
            )
            por_producto[pid] = {
                "nombre": v.producto.nombre,
                "precio_venta": v.producto.precio_venta,
                "costo_receta": round(costo_unitario, 2),
                "margen_unitario": round(v.producto.precio_venta - costo_unitario, 2),
                "porcentaje_margen": round(
                    ((v.producto.precio_venta - costo_unitario) / v.producto.precio_venta * 100)
                    if v.producto.precio_venta > 0 else 0,
                    1,
                ),
                "unidades_vendidas": 0,
                "ingresos": 0.0,
                "margen_total": 0.0,
            }
        por_producto[pid]["unidades_vendidas"] += v.cantidad
        por_producto[pid]["ingresos"] += v.producto.precio_venta * v.cantidad
        por_producto[pid]["margen_total"] += por_producto[pid]["margen_unitario"] * v.cantidad

    gastos = db.query(func.sum(models.Gasto.monto)).filter(
        models.Gasto.fecha >= desde,
        models.Gasto.fecha <= hasta,
    ).scalar() or 0.0

    total_ingresos = sum(p["ingresos"] for p in por_producto.values())
    total_margen = sum(p["margen_total"] for p in por_producto.values())
    resultado_neto = total_margen - gastos

    return {
        "desde": desde,
        "hasta": hasta,
        "total_ingresos": round(total_ingresos, 2),
        "total_margen_bruto": round(total_margen, 2),
        "gastos_operativos": round(gastos, 2),
        "resultado_neto": round(resultado_neto, 2),
        "por_producto": [
            {**v, "ingresos": round(v["ingresos"], 2), "margen_total": round(v["margen_total"], 2)}
            for v in sorted(por_producto.values(), key=lambda x: x["margen_total"], reverse=True)
        ],
    }


@router.get("/dia")
def rentabilidad_dia(
    fecha: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.get_current_user),
):
    hoy = fecha or date.today()
    return _calcular_periodo(db, hoy, hoy)


@router.get("/semana")
def rentabilidad_semana(
    fecha: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.get_current_user),
):
    hasta = fecha or date.today()
    desde = hasta - timedelta(days=6)
    return _calcular_periodo(db, desde, hasta)


@router.get("/mes")
def rentabilidad_mes(
    fecha: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.get_current_user),
):
    hasta = fecha or date.today()
    desde = hasta.replace(day=1)
    return _calcular_periodo(db, desde, hasta)
