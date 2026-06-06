from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database import engine
import models
from routers import auth, ventas, stock, productos, proveedores, caja, gastos, rentabilidad, pdf
from seed import run_seed

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Resto Analytics API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(ventas.router)
app.include_router(stock.router)
app.include_router(productos.router)
app.include_router(proveedores.router)
app.include_router(caja.router)
app.include_router(gastos.router)
app.include_router(rentabilidad.router)
app.include_router(pdf.router)


@app.on_event("startup")
async def startup_event():
    run_seed()


@app.get("/")
def root():
    return {"status": "ok", "app": "Resto Analytics API"}


@app.get("/health")
def health():
    return {"status": "healthy"}
