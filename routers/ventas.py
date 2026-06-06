from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, cast, Date
from datetime import date, timedelta
from typing import List, Optional
from pydantic import BaseModel
from database import get_db
import models
import auth as auth_utils

router = APIRouter(prefix="/ventas", tags=["ventas"])


class VentaItem(BaseModel):
    producto_id: int
    cantidad: int
    canal: str


class VentaCreate(BaseModel):
    fecha: date
    items: List[VentaItem]


class VentaOut(BaseModel):
    id: int
    fecha: date
    producto_id: int
    producto_nombre: str
    cantidad: int
    canal: str
    registrado_por: Optional[str]

    class Config:
        from_attributes = True


def _descontar_stock(db: Session, producto_id: int, cantidad: int, fecha: date, registrado_por: str):
    recetas = db.query(models.Receta).filter(models.Receta.producto_id == producto_id).all()
    for receta in recetas:
        ing = db.query(models.Ingrediente).filter(models.Ingrediente.id == receta.ingrediente_id).first()
        if ing:
            consumo = receta.cantidad * cantidad
            ing.stock_actual = max(0.0, ing.stock_actual - consumo)
            mov = models.MovimientoStock(
                fecha=fecha,
                ingrediente_id=ing.id,
                cantidad=consumo,
                tipo="salida",
                referencia=f"Venta producto_id={producto_id}",
            )
            db.add(mov)


@router.post("/", response_model=List[VentaOut])
def crear_ventas(
    payload: VentaCreate,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.require_encargado),
):
    creadas = []
    for item in payload.items:
        if item.cantidad <= 0:
            continue
        venta = models.Venta(
            fecha=payload.fecha,
            producto_id=item.producto_id,
            cantidad=item.cantidad,
            canal=item.canal,
            registrado_por=current_user.username,
        )
        db.add(venta)
        db.flush()
        _descontar_stock(db, item.producto_id, item.cantidad, payload.fecha, current_user.username)
        creadas.append(venta)
    db.commit()
    for v in creadas:
        db.refresh(v)
    return [
        VentaOut(
            id=v.id,
            fecha=v.fecha,
            producto_id=v.producto_id,
            producto_nombre=v.producto.nombre,
            cantidad=v.cantidad,
            canal=v.canal,
            registrado_por=v.registrado_por,
        )
        for v in creadas
    ]


@router.get("/", response_model=List[VentaOut])
def listar_ventas(
    fecha_desde: Optional[date] = None,
    fecha_hasta: Optional[date] = None,
    canal: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.get_current_user),
):
    q = db.query(models.Venta)
    if fecha_desde:
        q = q.filter(models.Venta.fecha >= fecha_desde)
    if fecha_hasta:
        q = q.filter(models.Venta.fecha <= fecha_hasta)
    if canal:
        q = q.filter(models.Venta.canal == canal)
    ventas = q.order_by(models.Venta.fecha.desc()).all()
    return [
        VentaOut(
            id=v.id,
            fecha=v.fecha,
            producto_id=v.producto_id,
            producto_nombre=v.producto.nombre,
            cantidad=v.cantidad,
            canal=v.canal,
            registrado_por=v.registrado_por,
        )
        for v in ventas
    ]


@router.get("/dashboard")
def dashboard(fecha: Optional[date] = None, db: Session = Depends(get_db), current_user: models.Usuario = Depends(auth_utils.get_current_user)):
    hoy = fecha or date.today()
    ventas_hoy = db.query(models.Venta).filter(models.Venta.fecha == hoy).all()

    total_venta = 0.0
    total_unidades = 0
    margen_bruto = 0.0
    top_productos = {}

    for v in ventas_hoy:
        precio = v.producto.precio_venta
        total_venta += precio * v.cantidad
        total_unidades += v.cantidad

        costo_unitario = sum(
            r.cantidad * r.ingrediente.precio_promedio_compra
            for r in v.producto.recetas
        )
        margen_bruto += (precio - costo_unitario) * v.cantidad

        nombre = v.producto.nombre
        top_productos[nombre] = top_productos.get(nombre, 0) + v.cantidad

    top_3 = sorted(top_productos.items(), key=lambda x: x[1], reverse=True)[:3]

    stock_critico = db.query(models.Ingrediente).filter(
        models.Ingrediente.stock_actual <= models.Ingrediente.umbral_alerta
    ).all()

    gastos_hoy = db.query(func.sum(models.Gasto.monto)).filter(models.Gasto.fecha == hoy).scalar() or 0.0
    resultado_neto = margen_bruto - gastos_hoy

    return {
        "fecha": hoy,
        "venta_total": round(total_venta, 2),
        "unidades_vendidas": total_unidades,
        "margen_bruto": round(margen_bruto, 2),
        "resultado_neto": round(resultado_neto, 2),
        "gastos_operativos": round(gastos_hoy, 2),
        "top_3_productos": [{"nombre": n, "cantidad": c} for n, c in top_3],
        "stock_critico": [
            {
                "id": i.id,
                "nombre": i.nombre,
                "stock_actual": i.stock_actual,
                "umbral_alerta": i.umbral_alerta,
                "unidad": i.unidad,
            }
            for i in stock_critico
        ],
    }


@router.get("/por-canal")
def ventas_por_canal(
    fecha_desde: Optional[date] = None,
    fecha_hasta: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.get_current_user),
):
    hoy = date.today()
    desde = fecha_desde or (hoy - timedelta(days=7))
    hasta = fecha_hasta or hoy

    ventas = db.query(models.Venta).filter(
        models.Venta.fecha >= desde,
        models.Venta.fecha <= hasta,
    ).all()

    mostrador_total = 0.0
    delivery_total = 0.0
    mostrador_por_producto = {}
    delivery_por_producto = {}

    for v in ventas:
        monto = v.producto.precio_venta * v.cantidad
        nombre = v.producto.nombre
        if v.canal == "mostrador":
            mostrador_total += monto
            mostrador_por_producto[nombre] = mostrador_por_producto.get(nombre, 0) + v.cantidad
        else:
            delivery_total += monto
            delivery_por_producto[nombre] = delivery_por_producto.get(nombre, 0) + v.cantidad

    return {
        "periodo": {"desde": desde, "hasta": hasta},
        "mostrador": {
            "total": round(mostrador_total, 2),
            "top_productos": sorted(mostrador_por_producto.items(), key=lambda x: x[1], reverse=True),
        },
        "delivery": {
            "total": round(delivery_total, 2),
            "top_productos": sorted(delivery_por_producto.items(), key=lambda x: x[1], reverse=True),
        },
    }
