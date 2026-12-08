"""Adaptador HTTP (FastAPI) expondo CdssController como API."""

import logging
import re
from typing import Optional

from fastapi import Body, FastAPI, Path, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import requests
import uvicorn

from cdss_juntamed.controller.cdss_controller import CdssController
from cdss_juntamed.controller.schemas import (
    Atendimento,
    CarregarEtlRequest,
    CarregarEtlResponse,
    CriarAtendimento,
    CriarExameClinico,
    CriarPrescricao,
    CriarSessaoJunta,
    ErroResponse,
    HealthResponse,
    HistoricoPacienteResponse,
    ListaAtendimentosResponse,
    ListaAuditLogResponse,
    ListaCorpoClinicoResponse,
    ListaDiretrizesResponse,
    ListaExamesCriticosResponse,
    ListaMedicamentosResponse,
    ListaPrescricoesResponse,
    ListaSessoesJuntaResponse,
    ListaUnidadesResponse,
    PrescricaoResponse,
    RegistrarExameResponse,
    SessaoJunta,
    SessaoJuntaResponse,
    SincronizacaoCnesResponse,
    SituacaoRegistro,
    SofaResponse,
    ValidarJuntaRequest,
)
from cdss_juntamed.domain import DomainError

logger = logging.getLogger(__name__)


def _resolver_status_domain_error(exc: DomainError) -> int:
    """Mapeia DomainError (e subclasses) para 400, 404 ou 409."""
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
            content=ErroResponse(
                erro=str(exc),
                regra=getattr(exc, "rule_code", None),
            ).model_dump(),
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
    app = FastAPI(title="CDSS-JuntaMed API", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    _registrar_exception_handlers(app)

    # -----------------------------------------------------------------------
    # Saúde
    # -----------------------------------------------------------------------

    @app.get(
        "/health",
        tags=["Saúde"],
        status_code=status.HTTP_200_OK,
        response_model=HealthResponse,
    )
    def health() -> dict:
        return controller.health()

    # -----------------------------------------------------------------------
    # CNES e Corpo Clínico (FN-01)
    # -----------------------------------------------------------------------

    @app.post(
        "/api/cnes/sincronizar",
        tags=["CNES e Corpo Clínico"],
        status_code=status.HTTP_200_OK,
        response_model=SincronizacaoCnesResponse,
    )
    def sincronizar_cnes() -> dict:
        return controller.sincronizar_cnes_web()

    @app.get(
        "/api/unidades",
        tags=["CNES e Corpo Clínico"],
        status_code=status.HTTP_200_OK,
        response_model=ListaUnidadesResponse,
    )
    def listar_unidades(limite: int = Query(default=10, ge=1, le=100)) -> dict:
        return {"unidades": controller.listar_unidades(limite=limite)}

    @app.get(
        "/api/corpo-clinico",
        tags=["CNES e Corpo Clínico"],
        status_code=status.HTTP_200_OK,
        response_model=ListaCorpoClinicoResponse,
    )
    def consultar_corpo_clinico(
        crm: Optional[str] = Query(default=None, min_length=1, max_length=20),
        co_cnes: Optional[str] = Query(default=None, min_length=1, max_length=10),
        limite: int = Query(default=50, ge=1, le=100),
    ) -> dict:
        return {
            "corpo_clinico": controller.consultar_corpo_clinico(
                crm=crm, co_cnes=co_cnes, limite=limite
            )
        }

    # -----------------------------------------------------------------------
    # Pacientes e Atendimentos (FN-02, FN-03)
    # -----------------------------------------------------------------------

    @app.get(
        "/api/pacientes/{subject_id}/historico",
        tags=["Pacientes e Atendimentos"],
        status_code=status.HTTP_200_OK,
        response_model=HistoricoPacienteResponse,
    )
    def consultar_historico_paciente(
        subject_id: int = Path(..., gt=0),
    ) -> dict:
        return controller.consultar_historico_paciente(subject_id=subject_id)

    @app.get(
        "/api/atendimentos",
        tags=["Pacientes e Atendimentos"],
        status_code=status.HTTP_200_OK,
        response_model=ListaAtendimentosResponse,
    )
    def listar_atendimentos(limite: int = Query(default=50, ge=1, le=100)) -> dict:
        return {"atendimentos": controller.listar_atendimentos(limite=limite)}

    @app.post(
        "/api/atendimentos",
        tags=["Pacientes e Atendimentos"],
        status_code=status.HTTP_201_CREATED,
        response_model=Atendimento,
    )
    def abrir_atendimento(body: CriarAtendimento) -> dict:
        return controller.abrir_atendimento(body.model_dump())

    # -----------------------------------------------------------------------
    # Exames Clínicos e Escore SOFA (FN-04, FN-05 / Spec 1, FN-10)
    # -----------------------------------------------------------------------

    @app.get(
        "/api/atendimentos/{hadm_id}/exames-criticos",
        tags=["Exames e Escore SOFA"],
        status_code=status.HTTP_200_OK,
        response_model=ListaExamesCriticosResponse,
    )
    def listar_exames_criticos(
        hadm_id: int = Path(..., gt=0),
        limite: int = Query(default=50, ge=1, le=100),
        apenas_anormais: bool = Query(default=True),
    ):
        res = controller.listar_exames_criticos(
            hadm_id=hadm_id,
            limite=limite,
            apenas_anormais=apenas_anormais,
        )
        if not res.get("ok", True):
            status_exato = res.pop("_status_code", None)
            codigo = (
                status_exato
                if isinstance(status_exato, int)
                else _resolver_status_domain_error(DomainError(res.get("erro", "")))
            )
            return JSONResponse(status_code=codigo, content=res)
        res.pop("_status_code", None)
        return res

    @app.post(
        "/api/atendimentos/{hadm_id}/exames",
        tags=["Exames e Escore SOFA"],
        status_code=status.HTTP_201_CREATED,
        response_model=RegistrarExameResponse,
    )
    def registrar_exame(
        body: CriarExameClinico,
        hadm_id: int = Path(..., gt=0),
    ) -> dict:
        return controller.registrar_exame(hadm_id=hadm_id, dados=body.model_dump())

    @app.post(
        "/api/atendimentos/{hadm_id}/sofa",
        tags=["Exames e Escore SOFA"],
        status_code=status.HTTP_200_OK,
        response_model=SofaResponse,
    )
    def calcular_sofa(hadm_id: int = Path(..., gt=0)) -> dict:
        return controller.calcular_sofa(hadm_id=hadm_id)

    # -----------------------------------------------------------------------
    # Medicamentos e Prescrições (FN-07 / Spec 3)
    # -----------------------------------------------------------------------

    @app.get(
        "/api/medicamentos",
        tags=["Medicamentos e Prescrições"],
        status_code=status.HTTP_200_OK,
        response_model=ListaMedicamentosResponse,
    )
    def listar_medicamentos(
        situacao: Optional[SituacaoRegistro] = Query(default=None),
        limite: int = Query(default=50, ge=1, le=100),
    ) -> dict:
        return {
            "medicamentos": controller.listar_medicamentos(
                situacao=situacao, limite=limite
            )
        }

    @app.get(
        "/api/atendimentos/{hadm_id}/prescricoes",
        tags=["Medicamentos e Prescrições"],
        status_code=status.HTTP_200_OK,
        response_model=ListaPrescricoesResponse,
    )
    def listar_prescricoes(
        hadm_id: int = Path(..., gt=0),
        limite: int = Query(default=50, ge=1, le=100),
    ) -> dict:
        return {
            "prescricoes": controller.listar_prescricoes(hadm_id=hadm_id, limite=limite)
        }

    @app.post(
        "/api/atendimentos/{hadm_id}/prescrever",
        tags=["Medicamentos e Prescrições"],
        status_code=status.HTTP_200_OK,
        response_model=PrescricaoResponse,
    )
    def prescrever(
        body: CriarPrescricao,
        hadm_id: int = Path(..., gt=0),
    ):
        res = controller.prescrever(
            hadm_id=hadm_id,
            num_registro=body.num_registro,
            posologia=body.posologia,
        )
        if not res.get("ok", True):
            status_exato = res.pop("_status_code", None)
            codigo = (
                status_exato
                if isinstance(status_exato, int)
                else _resolver_status_domain_error(DomainError(res.get("erro", "")))
            )
            return JSONResponse(status_code=codigo, content=res)
        res.pop("_status_code", None)
        return res

    # -----------------------------------------------------------------------
    # Junta Médica Multiagente e Diretrizes CONITEC (FN-06, FN-08, FN-09)
    # -----------------------------------------------------------------------

    @app.post(
        "/api/atendimentos/{hadm_id}/junta",
        tags=["Junta Médica e Diretrizes"],
        status_code=status.HTTP_200_OK,
        response_model=SessaoJuntaResponse,
    )
    def convocar_junta(
        body: CriarSessaoJunta,
        hadm_id: int = Path(..., gt=0),
    ) -> dict:
        return controller.convocar_junta(
            hadm_id=hadm_id,
            hipotese=body.hipotese_assistente,
            agentes_ids=body.agentes_ids,
        )

    @app.get(
        "/api/atendimentos/{hadm_id}/juntas",
        tags=["Junta Médica e Diretrizes"],
        status_code=status.HTTP_200_OK,
        response_model=ListaSessoesJuntaResponse,
    )
    def listar_juntas_atendimento(
        hadm_id: int = Path(..., gt=0),
        limite: int = Query(default=50, ge=1, le=100),
    ) -> dict:
        return {
            "sessoes": controller.listar_juntas_atendimento(
                hadm_id=hadm_id, limite=limite
            )
        }

    @app.get(
        "/api/juntas/{id_sessao}",
        tags=["Junta Médica e Diretrizes"],
        status_code=status.HTTP_200_OK,
        response_model=SessaoJuntaResponse,
    )
    def consultar_deliberacoes_junta(
        id_sessao: int = Path(..., gt=0),
    ) -> dict:
        return controller.consultar_deliberacoes_junta(id_sessao=id_sessao)

    @app.post(
        "/api/juntas/{id_sessao}/validar",
        tags=["Junta Médica e Diretrizes"],
        status_code=status.HTTP_200_OK,
        response_model=SessaoJunta,
    )
    def validar_sessao_junta(
        id_sessao: int = Path(..., gt=0),
        body: Optional[ValidarJuntaRequest] = Body(default=None),
    ) -> dict:
        return controller.validar_sessao_junta(
            id_sessao=id_sessao,
            validado_por_crm=body.validado_por_crm if body else None,
            observacao=body.observacao if body else None,
        )

    @app.get(
        "/api/diretrizes",
        tags=["Junta Médica e Diretrizes"],
        status_code=status.HTTP_200_OK,
        response_model=ListaDiretrizesResponse,
    )
    def buscar_diretrizes(
        termo: str = Query(default="", max_length=200),
    ) -> dict:
        return {"diretrizes": controller.buscar_diretrizes(termo=termo)}

    # -----------------------------------------------------------------------
    # Auditoria ETL e Carga Completa
    # -----------------------------------------------------------------------

    @app.post(
        "/api/etl/carregar",
        tags=["Auditoria ETL"],
        status_code=status.HTTP_200_OK,
        response_model=CarregarEtlResponse,
    )
    def carregar_dados_etl(
        body: Optional[CarregarEtlRequest] = Body(default=None),
    ) -> dict:
        req = body or CarregarEtlRequest()
        return controller.carregar_dados_etl(
            modo=req.modo,
            baixar_fontes=req.baixar_fontes,
            limite_anvisa=req.limite_anvisa,
            limite_pacientes=req.limite_pacientes,
            limite_exames=req.limite_exames,
        )

    @app.get(
        "/api/etl/auditoria",
        tags=["Auditoria ETL"],
        status_code=status.HTTP_200_OK,
        response_model=ListaAuditLogResponse,
    )
    def listar_auditoria_etl(
        fonte: Optional[str] = Query(default=None, min_length=1, max_length=50),
        limite: int = Query(default=50, ge=1, le=100),
    ) -> dict:
        return {
            "registros": controller.listar_auditoria_etl(fonte=fonte, limite=limite)
        }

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
