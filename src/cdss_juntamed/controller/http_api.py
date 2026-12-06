"""Adaptador HTTP (FastAPI) expondo CdssController como API."""

from fastapi import FastAPI, Query, status
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from cdss_juntamed.controller.cdss_controller import CdssController


def criar_app(controller: CdssController) -> FastAPI:
    """Cria e configura a aplicação FastAPI conectada ao CdssController."""
    app = FastAPI(title="CDSS-JuntaMed API", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.get("/health", status_code=status.HTTP_200_OK)
    def health() -> dict:
        return controller.health()

    @app.get("/api/unidades", status_code=status.HTTP_200_OK)
    def listar_unidades(limite: int = Query(default=10, ge=1, le=100)) -> dict:
        return {"unidades": controller.listar_unidades(limite=limite)}

    return app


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

