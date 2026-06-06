from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import date
from typing import List, Optional
from pydantic import BaseModel
from database import get_db
import models
import auth as auth_utils

router = APIRouter(prefix="/proveedores", tags=["proveedores"])


class CompraCreate(BaseModel):
    fecha: date
    proveedor: str
    ingrediente_id: int
    cantidad: float
    precio_total: float


class CompraOut(BaseModel):
    id: int
    fecha: date
    proveedor: str
    ingrediente_id: int
    ingrediente_nombre: str
    cantidad: float
    precio_total: float
    registrado_por: Optional[str]

    class Config:
        from_attributes = True


@router.post("/", response_model=CompraOut)
def registrar_compra(
    payload: CompraCreate,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.require_encargado),
):
    ing = db.query(models.Ingrediente).filter(models.Ingrediente.id == payload.ingrediente_id).first()
    if not ing:
        raise HTTPException(status_code=404, detail="Ingrediente no encontrado")

    compra = models.CompraProveedor(
        fecha=payload.fecha,
        proveedor=payload.proveedor,
        ingrediente_id=payload.ingrediente_id,
        cantidad=payload.cantidad,
        precio_total=payload.precio_total,
        registrado_por=current_user.username,
    )
    db.add(compra)

    # Actualizar stock
    ing.stock_actual += payload.cantidad

    # Actualizar precio promedio ponderado
    compras_previas = db.query(models.CompraProveedor).filter(
        models.CompraProveedor.ingrediente_id == payload.ingrediente_id
    ).all()
    total_cantidad = sum(c.cantidad for c in compras_previas) + payload.cantidad
    total_costo = sum(c.precio_total for c in compras_previas) + payload.precio_total
    ing.precio_promedio_compra = total_costo / total_cantidad if total_cantidad > 0 else 0.0

    mov = models.MovimientoStock(
        fecha=payload.fecha,
        ingrediente_id=ing.id,
        cantidad=payload.cantidad,
        tipo="entrada",
        referencia=f"Compra a {payload.proveedor}",
    )
    db.add(mov)
    db.commit()
    db.refresh(compra)

    return CompraOut(
        id=compra.id,
        fecha=compra.fecha,
        proveedor=compra.proveedor,
        ingrediente_id=compra.ingrediente_id,
        ingrediente_nombre=ing.nombre,
        cantidad=compra.cantidad,
        precio_total=compra.precio_total,
        registrado_por=compra.registrado_por,
    )


@router.get("/", response_model=List[CompraOut])
def listar_compras(
    fecha_desde: Optional[date] = None,
    fecha_hasta: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.get_current_user),
):
    q = db.query(models.CompraProveedor)
    if fecha_desde:
        q = q.filter(models.CompraProveedor.fecha >= fecha_desde)
    if fecha_hasta:
        q = q.filter(models.CompraProveedor.fecha <= fecha_hasta)
    compras = q.order_by(models.CompraProveedor.fecha.desc()).all()
    return [
        CompraOut(
            id=c.id,
            fecha=c.fecha,
            proveedor=c.proveedor,
            ingrediente_id=c.ingrediente_id,
            ingrediente_nombre=c.ingrediente.nombre,
            cantidad=c.cantidad,
            precio_total=c.precio_total,
            registrado_por=c.registrado_por,
        )
        for c in compras
    ]
