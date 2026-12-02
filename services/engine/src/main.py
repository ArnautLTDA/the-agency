"""Entrypoint FastAPI + lifespan minimo do Engine-Core (:8000)."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import ValidationError

from .api.router import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Importacao tardia mantem a descoberta de rotas independente do startup.
    from .config import load_settings

    try:
        app.state.settings = load_settings()
    except ValidationError:
        raise RuntimeError(
            "Configuracao invalida: verifique GEMINI_API_KEY, "
            "AGENCY_SECRET_KEY e MAX_CONCURRENT_AGENTS."
        ) from None
    yield


app = FastAPI(lifespan=lifespan)
app.include_router(router)
