import asyncio
import logging

from fastapi import FastAPI

from src.ingestion.webhook import router as ingestion_router
from src.orchestration.worker import run_worker

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="PatchPilot CI Debugger")
app.include_router(ingestion_router)


@app.on_event("startup")
async def _start_worker() -> None:
    asyncio.create_task(run_worker(poll_interval=5.0))
