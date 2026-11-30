import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import text

from app.assistant.router import router as assistant_router
from app.core.config import get_settings
from app.core.database import engine
from app.core.events import DEPOSIT_IMPORTED, PROCESS_REQUESTED
from app.core.kafka.consumer import DepositConsumer, EventHandler
from app.core.kafka.producer import EventPublisher
from app.deposits.router import router as deposits_router
from app.imports.handlers import handle_deposit_imported
from app.imports.router import router as imports_router
from app.policies.embeddings import get_model
from app.policies.index import get_es, index_status
from app.policies.router import router as policies_router
from app.processing.handlers import handle_process_requested
from app.processing.router import router as processing_router
from app.users.router import router as users_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")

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
    await prepare_policy_search()
    try:
        yield
    finally:
        await consumer.stop()
        await publisher.stop()
        await get_es().close()
        await engine.dispose()


async def prepare_policy_search() -> None:
    """Load the embedding model now (not on the first question) and check the index."""
    await run_in_threadpool(get_model)
    try:
        chunks = await index_status()
    except Exception as exc:  # ES down should not stop the deposits API
        log.warning("Elasticsearch unavailable (%s); policy search will fail until it is up", exc)
        return
    if not chunks:
        log.warning("Policy index is missing or empty. Run: uv run python -m app.policies.index")
    else:
        log.info("Policy index ready: %d chunks", chunks)


app = FastAPI(title="Deposit Operations API", version="0.1.0", lifespan=lifespan)
app.include_router(imports_router)
app.include_router(processing_router)
app.include_router(deposits_router)
app.include_router(policies_router)
app.include_router(assistant_router)
app.include_router(users_router)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return {"status": "ok"}
