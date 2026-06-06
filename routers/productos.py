from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel
from database import get_db
import models
import auth as auth_utils

router = APIRouter(prefix="/productos", tags=["productos"])


class RecetaItem(BaseModel):
    ingrediente_id: int
    cantidad: float


class ProductoCreate(BaseModel):
    nombre: str
    precio_venta: float
    activo: bool = True
    recetas: List[RecetaItem] = []


class ProductoUpdate(BaseModel):
    nombre: Optional[str] = None
    precio_venta: Optional[float] = None
    activo: Optional[bool] = None
    recetas: Optional[List[RecetaItem]] = None


class RecetaOut(BaseModel):
    ingrediente_id: int
    ingrediente_nombre: str
    cantidad: float
    unidad: str


class ProductoOut(BaseModel):
    id: int
    nombre: str
    precio_venta: float
    activo: bool
    recetas: List[RecetaOut]

    class Config:
        from_attributes = True


def _build_producto_out(p: models.Producto) -> ProductoOut:
    return ProductoOut(
        id=p.id,
        nombre=p.nombre,
        precio_venta=p.precio_venta,
        activo=p.activo,
        recetas=[
            RecetaOut(
                ingrediente_id=r.ingrediente_id,
                ingrediente_nombre=r.ingrediente.nombre,
                cantidad=r.cantidad,
                unidad=r.ingrediente.unidad,
            )
            for r in p.recetas
        ],
    )


@router.get("/", response_model=List[ProductoOut])
def listar_productos(
    solo_activos: bool = True,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.get_current_user),
):
    q = db.query(models.Producto)
    if solo_activos:
        q = q.filter(models.Producto.activo == True)
    productos = q.order_by(models.Producto.nombre).all()
    return [_build_producto_out(p) for p in productos]


@router.post("/", response_model=ProductoOut)
def crear_producto(
    payload: ProductoCreate,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.require_dueno),
):
    producto = models.Producto(
        nombre=payload.nombre,
        precio_venta=payload.precio_venta,
        activo=payload.activo,
    )
    db.add(producto)
    db.flush()
    for r in payload.recetas:
        receta = models.Receta(
            producto_id=producto.id,
            ingrediente_id=r.ingrediente_id,
            cantidad=r.cantidad,
        )
        db.add(receta)
    db.commit()
    db.refresh(producto)
    return _build_producto_out(producto)


@router.put("/{producto_id}", response_model=ProductoOut)
def actualizar_producto(
    producto_id: int,
    payload: ProductoUpdate,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.require_dueno),
):
    producto = db.query(models.Producto).filter(models.Producto.id == producto_id).first()
    if not producto:
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    if payload.nombre is not None:
        producto.nombre = payload.nombre
    if payload.precio_venta is not None:
        producto.precio_venta = payload.precio_venta
    if payload.activo is not None:
        producto.activo = payload.activo

    if payload.recetas is not None:
        db.query(models.Receta).filter(models.Receta.producto_id == producto_id).delete()
        for r in payload.recetas:
            db.add(models.Receta(producto_id=producto_id, ingrediente_id=r.ingrediente_id, cantidad=r.cantidad))

    db.commit()
    db.refresh(producto)
    return _build_producto_out(producto)


@router.delete("/{producto_id}")
def desactivar_producto(
    producto_id: int,
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(auth_utils.require_dueno),
):
    producto = db.query(models.Producto).filter(models.Producto.id == producto_id).first()
    if not producto:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    producto.activo = False
    db.commit()
    return {"ok": True}
