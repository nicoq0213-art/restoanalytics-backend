from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import date, timedelta
from typing import List, Optional
from pydantic import BaseModel
from database import get_db
import models
import auth as auth_utils

router = APIRouter(prefix="/gastos", tags=["gastos"])


class GastoCreate(BaseModel):
    fecha: date
    descripcion: str
    monto: float
    categoria: str


class GastoOut(BaseModel):
    id: int
    fecha: date
    descripcion: str
    monto: float
    categoria: str
    registrado_por: Optional[str]

    class Config:
        from_attributes = True


@router.post("/", response_model=GastoOut)
def crear_gasto(
    payload: GastoCreate,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.require_encargado),
):
    gasto = models.Gasto(
        fecha=payload.fecha,
        descripcion=payload.descripcion,
        monto=payload.monto,
        categoria=payload.categoria,
        registrado_por=current_user.username,
    )
    db.add(gasto)
    db.commit()
    db.refresh(gasto)
    return gasto


@router.get("/", response_model=List[GastoOut])
def listar_gastos(
    fecha_desde: Optional[date] = None,
    fecha_hasta: Optional[date] = None,
    categoria: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.get_current_user),
):
    q = db.query(models.Gasto)
    if fecha_desde:
        q = q.filter(models.Gasto.fecha >= fecha_desde)
    if fecha_hasta:
        q = q.filter(models.Gasto.fecha <= fecha_hasta)
    if categoria:
        q = q.filter(models.Gasto.categoria == categoria)
    return q.order_by(models.Gasto.fecha.desc()).all()


@router.delete("/{gasto_id}")
def eliminar_gasto(
    gasto_id: int,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.require_encargado),
):
    gasto = db.query(models.Gasto).filter(models.Gasto.id == gasto_id).first()
    if not gasto:
        raise HTTPException(status_code=404, detail="Gasto no encontrado")
    db.delete(gasto)
    db.commit()
    return {"ok": True}
