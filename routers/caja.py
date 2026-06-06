from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import date
from typing import List, Optional
from pydantic import BaseModel
from database import get_db
import models
import auth as auth_utils

router = APIRouter(prefix="/caja", tags=["caja"])


class CajaCreate(BaseModel):
    fecha: date
    efectivo: float
    tarjeta: float


class CajaOut(BaseModel):
    id: int
    fecha: date
    efectivo: float
    tarjeta: float
    total_sistema: float
    diferencia: float

    class Config:
        from_attributes = True


def _calcular_total_sistema(db: Session, fecha: date) -> float:
    ventas = db.query(models.Venta).filter(models.Venta.fecha == fecha).all()
    return sum(v.producto.precio_venta * v.cantidad for v in ventas)


@router.post("/", response_model=CajaOut)
def registrar_caja(
    payload: CajaCreate,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.require_encargado),
):
    existente = db.query(models.CajaDiaria).filter(models.CajaDiaria.fecha == payload.fecha).first()
    total_sistema = _calcular_total_sistema(db, payload.fecha)
    total_declarado = payload.efectivo + payload.tarjeta
    diferencia = total_declarado - total_sistema

    if existente:
        existente.efectivo = payload.efectivo
        existente.tarjeta = payload.tarjeta
        existente.total_sistema = total_sistema
        existente.diferencia = diferencia
        db.commit()
        db.refresh(existente)
        return existente

    caja = models.CajaDiaria(
        fecha=payload.fecha,
        efectivo=payload.efectivo,
        tarjeta=payload.tarjeta,
        total_sistema=total_sistema,
        diferencia=diferencia,
    )
    db.add(caja)
    db.commit()
    db.refresh(caja)
    return caja


@router.get("/", response_model=List[CajaOut])
def listar_cajas(
    fecha_desde: Optional[date] = None,
    fecha_hasta: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.get_current_user),
):
    q = db.query(models.CajaDiaria)
    if fecha_desde:
        q = q.filter(models.CajaDiaria.fecha >= fecha_desde)
    if fecha_hasta:
        q = q.filter(models.CajaDiaria.fecha <= fecha_hasta)
    return q.order_by(models.CajaDiaria.fecha.desc()).all()


@router.get("/{fecha}", response_model=CajaOut)
def obtener_caja(
    fecha: date,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.get_current_user),
):
    caja = db.query(models.CajaDiaria).filter(models.CajaDiaria.fecha == fecha).first()
    if not caja:
        total_sistema = _calcular_total_sistema(db, fecha)
        return CajaOut(id=0, fecha=fecha, efectivo=0, tarjeta=0, total_sistema=total_sistema, diferencia=-total_sistema)
    return caja
