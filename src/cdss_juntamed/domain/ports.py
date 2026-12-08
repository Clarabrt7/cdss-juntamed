"""Contratos (Ports) da camada Domain."""

from typing import Optional, Protocol

from .exceptions import (
    BusinessRuleError,
    ConflictError,
    DomainError,
    NotFoundError,
    ValidationError,
)


class BancoPort(Protocol):
    """Contrato de persistência (PostgreSQL)."""

    def inicializar(self) -> None: ...
    def salvar_unidades(self, unidades: list[dict]) -> int: ...
    def listar_unidades(self, limite: int = 10) -> list[dict]: ...

    # FN-01
    def consultar_corpo_clinico(
        self,
        crm: Optional[str] = None,
        co_cnes: Optional[str] = None,
        limite: int = 50,
    ) -> list[dict]: ...

    # FN-02 e listagem de atendimentos
    def listar_atendimentos(self, limite: int = 50) -> list[dict]: ...
    def abrir_atendimento(self, dados: dict) -> dict: ...

    # FN-03
    def consultar_historico_paciente(self, subject_id: int) -> Optional[dict]: ...

    # FN-04 e FN-05
    def registrar_exame(self, hadm_id: int, dados: dict) -> dict: ...
    def listar_exames_criticos(
        self, hadm_id: int, limite: int = 50, apenas_anormais: bool = True
    ) -> list[dict]: ...

    # FN-06, FN-08 e validação da junta
    def obter_contexto_junta(
        self, hadm_id: int, agentes_ids: Optional[list[int]] = None
    ) -> dict: ...
    def registrar_sessao_junta(
        self,
        hadm_id: int,
        status_sessao: str,
        indice_discordancia: float,
        pareceres: list[dict],
    ) -> dict: ...
    def listar_juntas_atendimento(
        self, hadm_id: int, limite: int = 50
    ) -> list[dict]: ...
    def consultar_deliberacoes_junta(self, id_sessao: int) -> Optional[dict]: ...
    def validar_sessao_junta(
        self,
        id_sessao: int,
        validado_por_crm: Optional[str] = None,
        observacao: Optional[str] = None,
    ) -> Optional[dict]: ...

    # FN-07 e catálogo/histórico de prescrições
    def buscar_ultima_creatinina(self, hadm_id: int) -> Optional[float]: ...
    def buscar_medicamento(self, num_registro: str) -> Optional[dict]: ...
    def listar_medicamentos(
        self, situacao: Optional[str] = None, limite: int = 50
    ) -> list[dict]: ...
    def listar_prescricoes_atendimento(
        self, hadm_id: int, limite: int = 50
    ) -> list[dict]: ...
    def registrar_prescricao(
        self, hadm_id: int, num_registro: str, posologia: str, alerta_renal: bool
    ) -> None: ...
    def prescrever_com_alerta_atomico(
        self, hadm_id: int, num_registro: str, posologia: str
    ) -> dict: ...

    # FN-09
    def buscar_diretrizes_clinicas(self, termo: str = "") -> list[dict]: ...

    # FN-10
    def calcular_escore_sofa(self, hadm_id: int) -> dict: ...

    # Auditoria e Staging ETL (contratos prontos para ingestão de dados externos)
    def listar_auditoria_etl(
        self, fonte: Optional[str] = None, limite: int = 50
    ) -> list[dict]: ...
    def registrar_auditoria_etl(self, fonte: str, rejeicoes: list[dict]) -> int: ...
    def ingerir_lote_cnes_staging(
        self,
        unidades: list[dict],
        medicos: list[dict],
        lotacoes: list[dict],
        rejeicoes: list[dict],
    ) -> dict: ...
    def ingerir_lote_anvisa_staging(
        self, medicamentos: list[dict], rejeicoes: list[dict]
    ) -> dict: ...
    def ingerir_lote_mimic_staging(
        self,
        pacientes: list[dict],
        atendimentos: list[dict],
        exames: list[dict],
        rejeicoes: list[dict],
    ) -> dict: ...


class FonteWebPort(Protocol):
    """Contrato para consumo de dados web sem download (OpenDataSUS/CNES)."""

    def buscar_unidades_cnes(self) -> list[dict]: ...
    def buscar_profissionais_cnes(
        self, unidades: list[dict]
    ) -> tuple[list[dict], list[dict], list[dict]]: ...


class AnvisaFontePort(Protocol):
    """Contrato para extração e normalização do catálogo de medicamentos ANVISA."""

    def carregar_medicamentos(
        self,
        modo: str = "auto",
        baixar_fontes: bool = False,
        limite: int = 250,
    ) -> tuple[list[dict], list[dict]]: ...


class MimicFontePort(Protocol):
    """Contrato para extração e sanitização clínica MIMIC-IV Demo."""

    def carregar_dados_clinicos(
        self,
        lotacoes_disponiveis: list[dict],
        modo: str = "auto",
        baixar_fontes: bool = False,
        limite_pacientes: int = 25,
        limite_exames: int = 300,
    ) -> tuple[list[dict], list[dict], list[dict], list[dict]]: ...


class ModeloIAPort(Protocol):
    """Contrato do modelo de IA (Groq / Fallback determinístico)."""

    def gerar_parecer(
        self,
        hadm_id: int,
        hipotese: str,
        exames: list[dict],
        alergias: Optional[list[str]] = None,
        agentes: Optional[list[dict]] = None,
        diretrizes: Optional[list[dict]] = None,
    ) -> dict: ...


__all__ = [
    "DomainError",
    "ValidationError",
    "NotFoundError",
    "BusinessRuleError",
    "ConflictError",
    "BancoPort",
    "FonteWebPort",
    "AnvisaFontePort",
    "MimicFontePort",
    "ModeloIAPort",
]
