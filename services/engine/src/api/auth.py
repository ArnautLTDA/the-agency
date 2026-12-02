"""Autenticacao compartilhada para chamadas protegidas da API."""

import os
from fastapi import HTTPException, Request


def require_agency_key(request: Request) -> None:
    """Nao usa a chave padrao de desenvolvimento quando nao ha configuracao."""
    if not os.environ.get("AGENCY_SECRET_KEY"):
        raise HTTPException(status_code=503, detail="Chave de acesso nao configurada")
    try:
        from agency_common.auth import verify_agency_key
    except ImportError as exc:
        raise HTTPException(status_code=503, detail="Autenticacao compartilhada indisponivel") from exc
    verify_agency_key(request)
