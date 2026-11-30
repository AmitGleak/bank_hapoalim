import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.config import get_settings
from app.consumer import DepositConsumer
from app.db import engine
from app.kafka_producer import EventPublisher
from app.routes import deposits, imports, users

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    publisher = EventPublisher(settings)
    await publisher.start()
    app.state.publisher = publisher
    consumer = DepositConsumer(settings)
    await consumer.start()
    try:
        yield
    finally:
        await consumer.stop()
        await publisher.stop()
        await engine.dispose()


app = FastAPI(title="Deposit Operations API", version="0.1.0", lifespan=lifespan)
app.include_router(imports.router)
app.include_router(deposits.router)
app.include_router(users.router)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return {"status": "ok"}
