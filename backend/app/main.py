import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import engine
from app.core.events import DEPOSIT_IMPORTED, PROCESS_REQUESTED
from app.core.kafka.consumer import DepositConsumer, EventHandler
from app.core.kafka.producer import EventPublisher
from app.deposits.router import router as deposits_router
from app.imports.handlers import handle_deposit_imported
from app.imports.router import router as imports_router
from app.processing.handlers import handle_process_requested
from app.processing.router import router as processing_router
from app.users.router import router as users_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

# Which module handles which event type on deposits.events.
EVENT_HANDLERS: dict[str, EventHandler] = {
    DEPOSIT_IMPORTED: handle_deposit_imported,
    PROCESS_REQUESTED: handle_process_requested,
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    publisher = EventPublisher(settings)
    await publisher.start()
    app.state.publisher = publisher
    consumer = DepositConsumer(settings, EVENT_HANDLERS)
    await consumer.start()
    try:
        yield
    finally:
        await consumer.stop()
        await publisher.stop()
        await engine.dispose()


app = FastAPI(title="Deposit Operations API", version="0.1.0", lifespan=lifespan)
app.include_router(imports_router)
app.include_router(processing_router)
app.include_router(deposits_router)
app.include_router(users_router)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return {"status": "ok"}
