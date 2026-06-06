from sqlalchemy import Column, Integer, String, Float, Date, DateTime, ForeignKey, Boolean, Enum, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from database import Base


class RolEnum(str, enum.Enum):
    dueno = "dueño"
    encargado = "encargado"


class CanalEnum(str, enum.Enum):
    mostrador = "mostrador"
    delivery = "delivery"


class TipoMovEnum(str, enum.Enum):
    entrada = "entrada"
    salida = "salida"


class CategoriaGastoEnum(str, enum.Enum):
    servicios = "servicios"
    personal = "personal"
    mantenimiento = "mantenimiento"
    otros = "otros"


class Usuario(Base):
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    rol = Column(String(20), nullable=False)


class Ingrediente(Base):
    __tablename__ = "ingredientes"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(100), nullable=False)
    stock_actual = Column(Float, default=0.0)
    unidad = Column(String(20), nullable=False)
    umbral_alerta = Column(Float, default=0.0)
    precio_promedio_compra = Column(Float, default=0.0)

    recetas = relationship("Receta", back_populates="ingrediente")
    movimientos = relationship("MovimientoStock", back_populates="ingrediente")
    compras = relationship("CompraProveedor", back_populates="ingrediente")


class Producto(Base):
    __tablename__ = "productos"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(100), nullable=False)
    precio_venta = Column(Float, nullable=False)
    activo = Column(Boolean, default=True)

    recetas = relationship("Receta", back_populates="producto")
    ventas = relationship("Venta", back_populates="producto")


class Receta(Base):
    __tablename__ = "recetas"

    id = Column(Integer, primary_key=True, index=True)
    producto_id = Column(Integer, ForeignKey("productos.id"), nullable=False)
    ingrediente_id = Column(Integer, ForeignKey("ingredientes.id"), nullable=False)
    cantidad = Column(Float, nullable=False)

    producto = relationship("Producto", back_populates="recetas")
    ingrediente = relationship("Ingrediente", back_populates="recetas")


class Venta(Base):
    __tablename__ = "ventas"

    id = Column(Integer, primary_key=True, index=True)
    fecha = Column(Date, nullable=False)
    producto_id = Column(Integer, ForeignKey("productos.id"), nullable=False)
    cantidad = Column(Integer, nullable=False)
    canal = Column(String(20), nullable=False)
    registrado_por = Column(String(50))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    producto = relationship("Producto", back_populates="ventas")


class MovimientoStock(Base):
    __tablename__ = "movimientos_stock"

    id = Column(Integer, primary_key=True, index=True)
    fecha = Column(Date, nullable=False)
    ingrediente_id = Column(Integer, ForeignKey("ingredientes.id"), nullable=False)
    cantidad = Column(Float, nullable=False)
    tipo = Column(String(10), nullable=False)
    referencia = Column(String(200))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    ingrediente = relationship("Ingrediente", back_populates="movimientos")


class CompraProveedor(Base):
    __tablename__ = "compras_proveedor"

    id = Column(Integer, primary_key=True, index=True)
    fecha = Column(Date, nullable=False)
    proveedor = Column(String(100), nullable=False)
    ingrediente_id = Column(Integer, ForeignKey("ingredientes.id"), nullable=False)
    cantidad = Column(Float, nullable=False)
    precio_total = Column(Float, nullable=False)
    registrado_por = Column(String(50))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    ingrediente = relationship("Ingrediente", back_populates="compras")


class CajaDiaria(Base):
    __tablename__ = "caja_diaria"

    id = Column(Integer, primary_key=True, index=True)
    fecha = Column(Date, unique=True, nullable=False)
    efectivo = Column(Float, default=0.0)
    tarjeta = Column(Float, default=0.0)
    total_sistema = Column(Float, default=0.0)
    diferencia = Column(Float, default=0.0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Gasto(Base):
    __tablename__ = "gastos"

    id = Column(Integer, primary_key=True, index=True)
    fecha = Column(Date, nullable=False)
    descripcion = Column(String(255), nullable=False)
    monto = Column(Float, nullable=False)
    categoria = Column(String(30), nullable=False)
    registrado_por = Column(String(50))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
