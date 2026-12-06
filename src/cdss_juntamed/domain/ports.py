"""Contratos e exceções base da camada Domain."""

from typing import Optional, Protocol


class DomainError(Exception):
    """Erro base de domínio."""

    def __init__(self, message: str = "", status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class ValidationError(DomainError):
    """Erro de validação de entrada/invariante de domínio (HTTP 400)."""

    def __init__(self, message: str = "") -> None:
        super().__init__(message, status_code=400)


class NotFoundError(DomainError):
    """Entidade não encontrada no repositório (HTTP 404)."""

    def __init__(self, message: str = "") -> None:
        super().__init__(message, status_code=404)


class BusinessRuleError(DomainError):
    """Violação de regra clínica/negócio R1–R8 (HTTP 409)."""

    def __init__(self, message: str = "") -> None:
        super().__init__(message, status_code=409)


class ConflictError(DomainError):
    """Conflito de estado/unicidade no repositório (HTTP 409)."""

    def __init__(self, message: str = "") -> None:
        super().__init__(message, status_code=409)


class BancoPort(Protocol):
    """Contrato de persistência (agnóstico de SGBD: SQLite / PostgreSQL)."""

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

    # FN-09
    def buscar_diretrizes_clinicas(self, termo: str = "") -> list[dict]: ...

    # FN-10
    def calcular_escore_sofa(self, hadm_id: int) -> dict: ...

    # Auditoria ETL
    def listar_auditoria_etl(
        self, fonte: Optional[str] = None, limite: int = 50
    ) -> list[dict]: ...


class FonteWebPort(Protocol):
    """Contrato para consumo de dados web sem download."""

    def buscar_unidades_cnes(self) -> list[dict]: ...


class ModeloIAPort(Protocol):
    """Contrato do modelo de IA."""

    def gerar_parecer(self, hadm_id: int, hipotese: str, exames: list[dict]) -> dict: ...
