from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import Column, Integer, String, Float, select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import declarative_base
import asyncio

app = FastAPI(title="Market-Place-Inc Monolito TP1")

DATABASE_URL = "mysql+aiomysql://root@localhost/monolito"

engine = create_async_engine(
    DATABASE_URL,
    echo=True,
    pool_size=5,
    max_overflow=10
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False
)

Base = declarative_base()


class Producto(Base):
    __tablename__ = "productos"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(100), nullable=False)
    precio = Column(Float, nullable=False)
    stock = Column(Integer, nullable=False)


class PedidoORM(Base):
    __tablename__ = "pedidos"

    id = Column(Integer, primary_key=True, index=True)
    producto_id = Column(Integer, nullable=False)
    cantidad = Column(Integer, nullable=False)
    total = Column(Float, nullable=False)


class CrearPedidoRequest(BaseModel):
    producto_id: int
    cantidad: int


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session


@app.on_event("startup")
async def startup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Producto))
        productos = result.scalars().all()

        if not productos:
            session.add_all([
                Producto(nombre="iPhone 15", precio=1200.0, stock=5),
                Producto(nombre="Notebook Gamer", precio=2500.0, stock=3),
                Producto(nombre="Auriculares", precio=150.0, stock=10),
            ])
            await session.commit()


@app.get("/products")
async def listar_productos(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Producto))
    productos = result.scalars().all()

    return [
        {
            "id": p.id,
            "nombre": p.nombre,
            "precio": p.precio,
            "stock": p.stock
        }
        for p in productos
    ]


@app.get("/products/{product_id}")
async def obtener_producto(product_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Producto).where(Producto.id == product_id)
    )
    producto = result.scalar_one_or_none()

    if not producto:
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    return {
        "id": producto.id,
        "nombre": producto.nombre,
        "precio": producto.precio,
        "stock": producto.stock
    }


@app.post("/orders", status_code=201)
async def crear_pedido(req: CrearPedidoRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Producto).where(Producto.id == req.producto_id)
    )
    producto = result.scalar_one_or_none()

    if not producto:
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    if producto.stock < req.cantidad:
        raise HTTPException(status_code=400, detail="Stock insuficiente")

    await asyncio.sleep(3)

    producto.stock -= req.cantidad

    pedido = PedidoORM(
        producto_id=req.producto_id,
        cantidad=req.cantidad,
        total=producto.precio * req.cantidad
    )

    db.add(pedido)
    await db.commit()

    return {
        "mensaje": "Pedido creado",
        "producto_id": req.producto_id,
        "cantidad": req.cantidad,
        "total": producto.precio * req.cantidad
    }


@app.get("/health")
async def health():
    return {"status": "ok"}