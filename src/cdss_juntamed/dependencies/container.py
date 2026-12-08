"""Injeção de dependências e fábrica de banco PostgreSQL."""

import os
from pathlib import Path

from cdss_juntamed.application import (
    AbrirAtendimentoUseCase,
    BuscarDiretrizesUseCase,
    CalcularSofaUseCase,
    CarregarDadosEtlUseCase,
    ConsultarCorpoClinicoUseCase,
    ConsultarDeliberacoesJuntaUseCase,
    ConsultarHistoricoPacienteUseCase,
    ConvocarJuntaUseCase,
    ListarAtendimentosUseCase,
    ListarAuditoriaEtlUseCase,
    ListarExamesCriticosUseCase,
    ListarJuntasAtendimentoUseCase,
    ListarMedicamentosUseCase,
    ListarPrescricoesUseCase,
    ListarUnidadesUseCase,
    PrescreverComAlertaUseCase,
    RegistrarExameUseCase,
    SincronizarCnesUseCase,
    ValidarSessaoJuntaUseCase,
)
from cdss_juntamed.controller import CdssController
from cdss_juntamed.domain import BancoPort
from cdss_juntamed.services import (
    AnvisaEtlService,
    CnesWebService,
    GroqModeloIAService,
    MimicEtlService,
    PostgresBancoService,
)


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
    db_backend = os.getenv("DB_BACKEND", "postgres").strip().lower()
    if db_backend not in ("postgres", "postgresql"):
        raise ValueError(
            f"Backend '{db_backend}' não suportado. O sistema opera exclusivamente via PostgreSQL."
        )

    dsn = os.getenv("DATABASE_URL", "").strip() or None
    banco = PostgresBancoService(
        dsn=dsn,
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME", "cdss_juntamed"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", "postgres"),
        sql_dir=raiz / "sql",
    )
    banco.inicializar()
    return "postgres", banco


def _resolver_caminho(raiz: Path, valor_env: str, padrao_relativo: str) -> Path:
    caminho = Path(valor_env.strip() or padrao_relativo)
    return caminho if caminho.is_absolute() else raiz / caminho


def build_controller(base_dir: Path | None = None, limite_cnes: int | None = None) -> CdssController:
    raiz = base_dir or Path(__file__).resolve().parents[3]
    _carregar_env(raiz)

    db_backend, banco = criar_banco(raiz)
    fonte_web = CnesWebService(
        api_url=os.getenv("CNES_API_URL", "https://apidadosabertos.saude.gov.br/cnes/estabelecimentos"),
        codigo_uf=os.getenv("CNES_CODIGO_UF", "24"),
        codigo_municipio=os.getenv("CNES_CODIGO_MUNICIPIO", "240810"),
        limit=limite_cnes or int(os.getenv("CNES_LIMIT", "10")),
    )
    fonte_anvisa = AnvisaEtlService(
        csv_path=_resolver_caminho(
            raiz,
            os.getenv("ANVISA_CSV_PATH", ""),
            "data/raw/anvisa_medicamentos.csv",
        ),
    )
    fonte_mimic = MimicEtlService(
        mimic_dir=_resolver_caminho(
            raiz,
            os.getenv("MIMIC_DIR_PATH", ""),
            "data/raw/mimic-iv-demo",
        ),
    )
    modelo_ia = GroqModeloIAService(
        api_key=os.getenv("GROQ_API_KEY", ""),
        model=os.getenv("GROQ_MODEL", "llama-3.1-8b-instant"),
    )

    return CdssController(
        sincronizar_uc=SincronizarCnesUseCase(banco=banco, fonte_web=fonte_web),
        listar_unidades_uc=ListarUnidadesUseCase(banco=banco),
        exames_criticos_uc=ListarExamesCriticosUseCase(banco=banco),
        convocar_junta_uc=ConvocarJuntaUseCase(banco=banco, modelo_ia=modelo_ia),
        prescrever_uc=PrescreverComAlertaUseCase(banco=banco),
        db_backend=db_backend,
        corpo_clinico_uc=ConsultarCorpoClinicoUseCase(banco=banco),
        listar_atendimentos_uc=ListarAtendimentosUseCase(banco=banco),
        abrir_atendimento_uc=AbrirAtendimentoUseCase(banco=banco),
        historico_paciente_uc=ConsultarHistoricoPacienteUseCase(banco=banco),
        registrar_exame_uc=RegistrarExameUseCase(banco=banco),
        calcular_sofa_uc=CalcularSofaUseCase(banco=banco),
        listar_medicamentos_uc=ListarMedicamentosUseCase(banco=banco),
        listar_prescricoes_uc=ListarPrescricoesUseCase(banco=banco),
        listar_juntas_uc=ListarJuntasAtendimentoUseCase(banco=banco),
        deliberacoes_junta_uc=ConsultarDeliberacoesJuntaUseCase(banco=banco),
        validar_junta_uc=ValidarSessaoJuntaUseCase(banco=banco),
        buscar_diretrizes_uc=BuscarDiretrizesUseCase(banco=banco),
        auditoria_etl_uc=ListarAuditoriaEtlUseCase(banco=banco),
        carregar_etl_uc=CarregarDadosEtlUseCase(
            banco=banco,
            fonte_cnes=fonte_web,
            fonte_anvisa=fonte_anvisa,
            fonte_mimic=fonte_mimic,
        ),
    )
