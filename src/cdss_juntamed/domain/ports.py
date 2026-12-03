"""Contratos base da camada Domain (sem DTOs/modelos específicos; implemente os seus aqui)."""

from typing import Optional, Protocol


class DomainError(Exception):
    """Erro base de domínio."""


class BancoPort(Protocol):
    """Contrato de persistência (SQLite atual; migravel para outro SGBD)."""

    def inicializar(self) -> None: ...
    def salvar_unidades(self, unidades: list[dict]) -> int: ...
    def listar_unidades(self, limite: int = 10) -> list[dict]: ...
    def listar_exames_criticos(self, hadm_id: int, limite: int = 50) -> list[dict]: ...
    def buscar_ultima_creatinina(self, hadm_id: int) -> Optional[float]: ...
    def buscar_medicamento(self, num_registro: str) -> Optional[dict]: ...
    def registrar_prescricao(
        self, hadm_id: int, num_registro: str, posologia: str, alerta_renal: bool
    ) -> None: ...


class FonteWebPort(Protocol):
    """Contrato para consumo de dados web sem download."""

    def buscar_unidades_cnes(self) -> list[dict]: ...


class ModeloIAPort(Protocol):
    """Contrato do modelo de IA (implementação deixada para você)."""

    def gerar_parecer(self, hadm_id: int, hipotese: str, exames: list[dict]) -> dict: ...
