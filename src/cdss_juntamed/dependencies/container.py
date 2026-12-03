"""Injeção de dependências e fábrica de banco (SQLite atual; migravel via DB_BACKEND)."""

import os
from pathlib import Path

from cdss_juntamed.application import (
    ConvocarJuntaUseCase,
    ListarExamesCriticosUseCase,
    ListarUnidadesUseCase,
    PrescreverComAlertaUseCase,
    SincronizarCnesUseCase,
)
from cdss_juntamed.controller import CdssController
from cdss_juntamed.domain import BancoPort
from cdss_juntamed.services import CnesWebService, ModeloIAServiceStub, SqliteBancoService


def _carregar_env(raiz: Path) -> None:
    env_file = raiz / ".env"
    if not env_file.exists():
        return
    for linha in env_file.read_text(encoding="utf-8").splitlines():
        limpa = linha.strip()
        if not limpa or limpa.startswith("#") or "=" not in limpa:
            continue
        chave, valor = limpa.split("=", 1)
        os.environ.setdefault(chave.strip(), valor.strip())


def criar_banco(raiz: Path) -> tuple[str, BancoPort]:
    db_backend = os.getenv("DB_BACKEND", "sqlite").strip().lower()
    if db_backend == "sqlite":
        db_rel = os.getenv("SQLITE_DB_PATH", "data/cdss_juntamed.db")
        db_path = Path(db_rel) if Path(db_rel).is_absolute() else raiz / db_rel
        banco = SqliteBancoService(db_path=db_path, sql_dir=raiz / "sql" / "sqlite")
        banco.inicializar()
        return db_backend, banco

    raise NotImplementedError(
        f"DB_BACKEND='{db_backend}' pronto para plugar aqui em dependencies/container.py."
    )


def build_controller(base_dir: Path | None = None) -> CdssController:
    raiz = base_dir or Path(__file__).resolve().parents[3]
    _carregar_env(raiz)

    db_backend, banco = criar_banco(raiz)
    fonte_web = CnesWebService(
        api_url=os.getenv("CNES_API_URL", "https://apidadosabertos.saude.gov.br/cnes/estabelecimentos"),
        codigo_uf=os.getenv("CNES_CODIGO_UF", "24"),
        codigo_municipio=os.getenv("CNES_CODIGO_MUNICIPIO", "240810"),
        limit=int(os.getenv("CNES_LIMIT", "10")),
    )
    modelo_ia = ModeloIAServiceStub()

    return CdssController(
        sincronizar_uc=SincronizarCnesUseCase(banco=banco, fonte_web=fonte_web),
        listar_unidades_uc=ListarUnidadesUseCase(banco=banco),
        exames_criticos_uc=ListarExamesCriticosUseCase(banco=banco),
        convocar_junta_uc=ConvocarJuntaUseCase(banco=banco, modelo_ia=modelo_ia),
        prescrever_uc=PrescreverComAlertaUseCase(banco=banco),
        db_backend=db_backend,
    )
