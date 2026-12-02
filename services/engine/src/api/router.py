"""Endpoints REST (/run, /resume, /run/{id}, /health)."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .auth import require_agency_key


class RunRequest(BaseModel):
    agent_id: str
    task: str
    workspace_dir: str | None = None
    max_iterations: int = Field(default=25, gt=0)


class ResumeRequest(BaseModel):
    decision: Literal["aprovado", "rejeitado", "feedback"]
    feedback: str | None = None


router = APIRouter(prefix="/api/v1")


def engine_unavailable() -> None:
    raise HTTPException(
        status_code=503,
        detail="Integracao com o motor ainda nao implementada")


@router.post("/run", dependencies=[Depends(require_agency_key)])
async def run(request: RunRequest):
    """Recebe o pedido; aguarda o contrato para encaminhar."""
    engine_unavailable()


@router.post("/run/{run_id}/resume", dependencies=[Depends(require_agency_key)])
async def resume(run_id: str, request: ResumeRequest):
    """Recebe uma decisao; ainda nao tem o motor para retomar."""
    engine_unavailable()


@router.get("/run/{run_id}", dependencies=[Depends(require_agency_key)])
async def get_run(run_id: str):
    """Consulta aguardando integracao com a persistencia real."""
    engine_unavailable()


@router.get("/health", status_code=503)
def health():
    return {"status": "verificações ainda não implementadas"}
