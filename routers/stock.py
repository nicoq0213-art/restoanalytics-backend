from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import date
from typing import List, Optional
from pydantic import BaseModel
from database import get_db
import models
import auth as auth_utils

router = APIRouter(prefix="/stock", tags=["stock"])


class IngredienteOut(BaseModel):
    id: int
    nombre: str
    stock_actual: float
    unidad: str
    umbral_alerta: float
    precio_promedio_compra: float

    class Config:
        from_attributes = True


class IngredienteCreate(BaseModel):
    nombre: str
    stock_actual: float = 0.0
    unidad: str
    umbral_alerta: float = 0.0
    precio_promedio_compra: float = 0.0


class IngredienteUpdate(BaseModel):
    nombre: Optional[str] = None
    unidad: Optional[str] = None
    umbral_alerta: Optional[float] = None
    precio_promedio_compra: Optional[float] = None


class AjusteStock(BaseModel):
    ingrediente_id: int
    cantidad: float
    motivo: Optional[str] = "Ajuste manual"


@router.get("/", response_model=List[IngredienteOut])
def listar_ingredientes(db: Session = Depends(get_db), current_user: models.Usuario = Depends(auth_utils.get_current_user)):
    return db.query(models.Ingrediente).order_by(models.Ingrediente.nombre).all()


@router.post("/", response_model=IngredienteOut)
def crear_ingrediente(
    payload: IngredienteCreate,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.require_dueno),
):
    ing = models.Ingrediente(**payload.dict())
    db.add(ing)
    db.commit()
    db.refresh(ing)
    return ing


@router.put("/{ingrediente_id}", response_model=IngredienteOut)
def actualizar_ingrediente(
    ingrediente_id: int,
    payload: IngredienteUpdate,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.require_dueno),
):
    ing = db.query(models.Ingrediente).filter(models.Ingrediente.id == ingrediente_id).first()
    if not ing:
        raise HTTPException(status_code=404, detail="Ingrediente no encontrado")
    for k, v in payload.dict(exclude_none=True).items():
        setattr(ing, k, v)
    db.commit()
    db.refresh(ing)
    return ing


@router.post("/ajuste")
def ajuste_manual(
    payload: AjusteStock,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.require_encargado),
):
    ing = db.query(models.Ingrediente).filter(models.Ingrediente.id == payload.ingrediente_id).first()
    if not ing:
        raise HTTPException(status_code=404, detail="Ingrediente no encontrado")
    ing.stock_actual += payload.cantidad
    if ing.stock_actual < 0:
        ing.stock_actual = 0.0
    mov = models.MovimientoStock(
        fecha=date.today(),
        ingrediente_id=ing.id,
        cantidad=abs(payload.cantidad),
        tipo="entrada" if payload.cantidad > 0 else "salida",
        referencia=payload.motivo,
    )
    db.add(mov)
    db.commit()
    db.refresh(ing)
    return {"ok": True, "stock_actual": ing.stock_actual}


@router.get("/movimientos")
def movimientos(
    ingrediente_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.get_current_user),
):
    q = db.query(models.MovimientoStock)
    if ingrediente_id:
        q = q.filter(models.MovimientoStock.ingrediente_id == ingrediente_id)
    return q.order_by(models.MovimientoStock.created_at.desc()).limit(200).all()
