"""FastAPI application: wires the routers and serves the single-page UI.

Layout
  state.py      shared clients, background jobs, RAG sub-process
  services.py   logic shared by routes
  routes/       one module per area (pipeline = main flow, benchmarks, rag, agent, system)
  ../web/       the UI (index.html + app.css + app.js)
"""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from cac.api import state
from cac.api.routes import agent, benchmarks, pipeline, rag, system

WEB = Path(__file__).resolve().parents[1] / "web"
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    state.start_rag_if_needed()
    yield
    state.stop_rag_if_started()


app = FastAPI(title="Call Compliance Agent", lifespan=lifespan)
for module in (system, pipeline, benchmarks, rag, agent):
    app.include_router(module.router)
app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(WEB / "index.html")
