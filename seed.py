"""
Carga datos demo realistas. Ejecutar solo si la base está vacía.
"""
from datetime import date, timedelta
import random
from database import SessionLocal, engine
import models
from auth import get_password_hash

models.Base.metadata.create_all(bind=engine)


def run_seed():
    db = SessionLocal()
    try:
        if db.query(models.Usuario).count() > 0:
            print("Base de datos ya tiene datos. Seed omitido.")
            return

        # ── Usuarios ──────────────────────────────────────────────
        db.add_all([
            models.Usuario(username="admin", password_hash=get_password_hash("RestoAdmin2026"), rol="dueño"),
            models.Usuario(username="encargado", password_hash=get_password_hash("RestoEnc2026"), rol="encargado"),
        ])
        db.flush()

        # ── Ingredientes ──────────────────────────────────────────
        ingredientes_data = [
            ("Muzzarella",    8.0,  "kg",    2.0,  2800.0),
            ("Harina",        20.0, "kg",    5.0,  180.0),
            ("Salsa de tomate", 12.0, "litros", 3.0, 320.0),
            ("Aceitunas",     2.0,  "kg",    0.5,  1200.0),
            ("Jamón",         3.0,  "kg",    1.0,  3500.0),
            ("Carne picada",  5.0,  "kg",    1.5,  4200.0),
            ("Cebolla",       4.0,  "kg",    1.0,  90.0),
            ("Aceite",        3.0,  "litros", 1.0,  850.0),
        ]
        ings = {}
        for nombre, stock, unidad, umbral, precio in ingredientes_data:
            ing = models.Ingrediente(
                nombre=nombre,
                stock_actual=stock,
                unidad=unidad,
                umbral_alerta=umbral,
                precio_promedio_compra=precio,
            )
            db.add(ing)
            db.flush()
            ings[nombre] = ing

        # ── Productos ─────────────────────────────────────────────
        productos_data = [
            ("Pizza Muzarella",      1800.0, [("Muzzarella", 0.4), ("Harina", 0.3), ("Salsa de tomate", 0.1), ("Aceite", 0.02)]),
            ("Pizza Napolitana",     2100.0, [("Muzzarella", 0.4), ("Harina", 0.3), ("Salsa de tomate", 0.15), ("Aceitunas", 0.1), ("Aceite", 0.02)]),
            ("Pizza Especial",       2500.0, [("Muzzarella", 0.5), ("Harina", 0.3), ("Salsa de tomate", 0.15), ("Jamón", 0.15), ("Aceitunas", 0.1), ("Aceite", 0.02)]),
            ("Empanadas x6 Carne",   1400.0, [("Carne picada", 0.3), ("Harina", 0.25), ("Cebolla", 0.1), ("Aceite", 0.03)]),
            ("Empanadas x6 Jamón",   1800.0, [("Jamón", 0.18), ("Harina", 0.25), ("Muzzarella", 0.15), ("Aceite", 0.03)]),
            ("Fugazza",              1600.0, [("Harina", 0.35), ("Muzzarella", 0.3), ("Cebolla", 0.2), ("Aceite", 0.03)]),
        ]
        prods = []
        for nombre, precio, receta in productos_data:
            p = models.Producto(nombre=nombre, precio_venta=precio, activo=True)
            db.add(p)
            db.flush()
            for ing_nombre, cantidad in receta:
                db.add(models.Receta(producto_id=p.id, ingrediente_id=ings[ing_nombre].id, cantidad=cantidad))
            prods.append(p)
        db.flush()

        # ── Ventas históricas (15 días) ───────────────────────────
        hoy = date.today()
        canales = ["mostrador", "delivery"]
        for dias_atras in range(15, 0, -1):
            fecha = hoy - timedelta(days=dias_atras)
            n_ventas = random.randint(4, 9)
            for _ in range(n_ventas):
                prod = random.choice(prods)
                cantidad = random.randint(1, 4)
                canal = random.choice(canales)
                venta = models.Venta(
                    fecha=fecha,
                    producto_id=prod.id,
                    cantidad=cantidad,
                    canal=canal,
                    registrado_por="encargado",
                )
                db.add(venta)
                # Movimiento de stock (salida)
                for r in prod.recetas:
                    consumo = r.cantidad * cantidad
                    ing = db.query(models.Ingrediente).filter(models.Ingrediente.id == r.ingrediente_id).first()
                    if ing:
                        db.add(models.MovimientoStock(
                            fecha=fecha,
                            ingrediente_id=ing.id,
                            cantidad=consumo,
                            tipo="salida",
                            referencia=f"Venta seed {prod.nombre}",
                        ))

        # ── Gastos operativos ─────────────────────────────────────
        categorias = ["servicios", "personal", "mantenimiento", "otros"]
        gastos_demo = [
            (hoy - timedelta(days=14), "Gas",             4500.0,  "servicios"),
            (hoy - timedelta(days=10), "Sueldos semana 1", 35000.0, "personal"),
            (hoy - timedelta(days=7),  "Electricidad",    6200.0,  "servicios"),
            (hoy - timedelta(days=5),  "Reparación horno", 8000.0, "mantenimiento"),
            (hoy - timedelta(days=3),  "Sueldos semana 2", 35000.0, "personal"),
            (hoy - timedelta(days=1),  "Bolsas delivery",  900.0,  "otros"),
        ]
        for fecha, desc, monto, cat in gastos_demo:
            db.add(models.Gasto(fecha=fecha, descripcion=desc, monto=monto, categoria=cat, registrado_por="encargado"))

        # ── Caja diaria (2 registros) ─────────────────────────────
        for dias_atras in [2, 1]:
            fecha_caja = hoy - timedelta(days=dias_atras)
            ventas_dia = db.query(models.Venta).filter(models.Venta.fecha == fecha_caja).all()
            total_sis = sum(v.producto.precio_venta * v.cantidad for v in ventas_dia)
            efectivo = round(total_sis * 0.6, 2)
            tarjeta = round(total_sis * 0.38, 2)
            dif = round((efectivo + tarjeta) - total_sis, 2)
            db.add(models.CajaDiaria(
                fecha=fecha_caja,
                efectivo=efectivo,
                tarjeta=tarjeta,
                total_sistema=round(total_sis, 2),
                diferencia=dif,
            ))

        # ── Compras de proveedor ──────────────────────────────────
        compras_demo = [
            (hoy - timedelta(days=12), "Lácteos Don Pedro", "Muzzarella",    10.0, 28000.0),
            (hoy - timedelta(days=12), "Harinera Sur",      "Harina",        25.0,  4500.0),
            (hoy - timedelta(days=8),  "Verduras Frescas",  "Cebolla",        5.0,   450.0),
            (hoy - timedelta(days=6),  "Frigorífico Norte", "Carne picada",   8.0, 33600.0),
            (hoy - timedelta(days=4),  "Lácteos Don Pedro", "Muzzarella",     5.0, 14000.0),
            (hoy - timedelta(days=2),  "Distribuidora Sur", "Salsa de tomate", 10.0, 3200.0),
        ]
        for fecha, proveedor, ing_nombre, cant, precio in compras_demo:
            ing = ings[ing_nombre]
            db.add(models.CompraProveedor(
                fecha=fecha,
                proveedor=proveedor,
                ingrediente_id=ing.id,
                cantidad=cant,
                precio_total=precio,
                registrado_por="encargado",
            ))
            ing.stock_actual += cant
            db.add(models.MovimientoStock(
                fecha=fecha,
                ingrediente_id=ing.id,
                cantidad=cant,
                tipo="entrada",
                referencia=f"Compra a {proveedor}",
            ))

        db.commit()
        print("Seed completado exitosamente.")

    except Exception as e:
        db.rollback()
        print(f"Error en seed: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()
