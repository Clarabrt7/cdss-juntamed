"""Adaptador HTTP (FastAPI) expondo CdssController como API."""

import logging
import re

from fastapi import FastAPI, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import requests
import uvicorn

from cdss_juntamed.controller.cdss_controller import CdssController
from cdss_juntamed.controller.schemas import (
    ErroResponse,
    HealthResponse,
    ListaUnidadesResponse,
)
from cdss_juntamed.domain import DomainError

logger = logging.getLogger(__name__)


def _resolver_status_domain_error(exc: DomainError) -> int:
    """Mapeia DomainError (e futuras subclasses) para 400, 404 ou 409."""
    status_attr = getattr(exc, "status_code", None)
    if isinstance(status_attr, int) and status_attr in (
        status.HTTP_400_BAD_REQUEST,
        status.HTTP_404_NOT_FOUND,
        status.HTTP_409_CONFLICT,
    ):
        return status_attr

    nome_classe = type(exc).__name__.lower()
    if "notfound" in nome_classe:
        return status.HTTP_404_NOT_FOUND
    if "conflict" in nome_classe or "businessrule" in nome_classe:
        return status.HTTP_409_CONFLICT
    if "validation" in nome_classe:
        return status.HTTP_400_BAD_REQUEST

    msg = str(exc).strip().lower()
    if any(
        termo in msg
        for termo in ("não encontrado", "nao encontrado", "não encontrada", "nao encontrada", "inexistente")
    ):
        return status.HTTP_404_NOT_FOUND
    if (
        re.match(r"^(regra\s+)?r[1-8]\b", msg)
        or msg.startswith("spec ")
        or any(
            termo in msg
            for termo in ("violad", "conflito", "já existe", "ja existe", "não está valido", "nao esta valido")
        )
    ):
        return status.HTTP_409_CONFLICT

    return status.HTTP_400_BAD_REQUEST


def _registrar_exception_handlers(app: FastAPI) -> None:
    """Registra handlers globais para evitar vazamento de stacktraces."""

    @app.exception_handler(DomainError)
    async def domain_error_handler(_request: Request, exc: DomainError) -> JSONResponse:
        codigo = _resolver_status_domain_error(exc)
        return JSONResponse(
            status_code=codigo,
            content=ErroResponse(erro=str(exc)).model_dump(),
        )

    @app.exception_handler(NotImplementedError)
    async def not_implemented_handler(
        _request: Request, exc: NotImplementedError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            content=ErroResponse(
                erro=str(exc) or "Funcionalidade ainda não implementada."
            ).model_dump(),
        )

    @app.exception_handler(requests.RequestException)
    async def external_request_handler(
        _request: Request, exc: requests.RequestException
    ) -> JSONResponse:
        logger.warning("Falha em requisição externa: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content=ErroResponse(
                erro=f"Falha ao comunicar com serviço externo: {exc}"
            ).model_dump(),
        )

    @app.exception_handler(Exception)
    async def unexpected_error_handler(
        _request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("Erro interno inesperado: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=ErroResponse(
                erro="Erro interno inesperado no servidor."
            ).model_dump(),
        )


def criar_app(controller: CdssController) -> FastAPI:
    """Cria e configura a aplicação FastAPI conectada ao CdssController."""
    metodo = FastAPI(title="CDSS-JuntaMed API", version="0.1.0")

    metodo.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    _registrar_exception_handlers(metodo)

    @metodo.get(
        "/health",
        status_code=status.HTTP_200_OK,
        response_model=HealthResponse,
    )
    def health() -> dict:
        return controller.health()

    @metodo.get(
        "/api/unidades",
        status_code=status.HTTP_200_OK,
        response_model=ListaUnidadesResponse,
    )
    
    def listar_unidades(limite: int = Query(default=10, ge=1, le=100)) -> dict:
        return {"unidades": controller.listar_unidades(limite=limite)}

    metodo.post("/api/cnes/sincronizar", status_code= status.HTTP_200_OK)
    def sinconizar():
        return

    return metodo


class _UvicornServerAdapter:
    """Mantém compatibilidade com run_api.py (serve_forever / server_close)."""

    def __init__(self, app: FastAPI, host: str, port: int) -> None:
        self._server = uvicorn.Server(uvicorn.Config(app, host=host, port=port))

    def serve_forever(self) -> None:
        self._server.run()

    def server_close(self) -> None:
        self._server.should_exit = True


def iniciar_micro_api(
    controller: CdssController, host: str = "127.0.0.1", port: int = 8000
) -> _UvicornServerAdapter:
    """Inicializa o servidor FastAPI via Uvicorn."""
    app = criar_app(controller)
    return _UvicornServerAdapter(app, host=host, port=port)
