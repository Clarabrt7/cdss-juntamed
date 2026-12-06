"""Value Objects e Enums clínicos validados da camada Domain."""

from dataclasses import dataclass
from enum import Enum

from .exceptions import ValidationError


class CategoriaRiscoRenal(str, Enum):
    BAIXO = "BAIXO"
    MODERADO = "MODERADO"
    ALTO = "ALTO"


class SituacaoRegistro(str, Enum):
    VALIDO = "VALIDO"
    INATIVO = "INATIVO"
    CANCELADO = "CANCELADO"


class RiscoDetectado(str, Enum):
    BAIXO = "BAIXO"
    MODERADO = "MODERADO"
    ALTO = "ALTO"
    CRITICO = "CRITICO"


class StatusSessao(str, Enum):
    EM_ANALISE = "EM_ANALISE"
    CONCLUIDA = "CONCLUIDA"
    REQUER_VALIDACAO_MEDICA = "REQUER_VALIDACAO_MEDICA"
    VALIDADA_MEDICO = "VALIDADA_MEDICO"
    REQUER_REVISAO = "REQUER_REVISAO"


def validar_id_positivo(valor: int, campo: str) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
        raise ValidationError(f"{campo} deve ser um inteiro positivo.")
    return valor


@dataclass(frozen=True)
class CoCnes:
    valor: str

    def __post_init__(self) -> None:
        limpo = (self.valor or "").strip()
        if not limpo.isdigit() or not (6 <= len(limpo) <= 7):
            raise ValidationError(
                "co_cnes deve conter de 6 a 7 dígitos numéricos válidos."
            )
        object.__setattr__(self, "valor", limpo)

    def __str__(self) -> str:
        return self.valor


@dataclass(frozen=True)
class Crm:
    valor: str

    def __post_init__(self) -> None:
        limpo = (self.valor or "").strip().upper()
        if not (4 <= len(limpo) <= 20) or not all(
            c.isalnum() or c in "-/" for c in limpo
        ):
            raise ValidationError(
                "crm deve conter entre 4 e 20 caracteres alfanuméricos válidos."
            )
        object.__setattr__(self, "valor", limpo)

    def __str__(self) -> str:
        return self.valor


@dataclass(frozen=True)
class NumRegistroAnvisa:
    valor: str

    def __post_init__(self) -> None:
        limpo = (self.valor or "").strip().upper()
        if not (9 <= len(limpo) <= 13) or not limpo.isalnum():
            raise ValidationError(
                "num_registro ANVISA deve conter entre 9 e 13 caracteres alfanuméricos."
            )
        object.__setattr__(self, "valor", limpo)

    def __str__(self) -> str:
        return self.valor


@dataclass(frozen=True)
class Idade:
    valor: int

    def __post_init__(self) -> None:
        if (
            isinstance(self.valor, bool)
            or not isinstance(self.valor, int)
            or not (0 <= self.valor <= 130)
        ):
            raise ValidationError("idade deve estar entre 0 e 130 anos.")


@dataclass(frozen=True)
class MotivoAdmissao:
    valor: str

    def __post_init__(self) -> None:
        limpo = (self.valor or "").strip()
        if not (5 <= len(limpo) <= 500):
            raise ValidationError(
                "motivo_admissao deve ter entre 5 e 500 caracteres."
            )
        object.__setattr__(self, "valor", limpo)

    def __str__(self) -> str:
        return self.valor


@dataclass(frozen=True)
class EscoreSofa:
    valor: int

    def __post_init__(self) -> None:
        if (
            isinstance(self.valor, bool)
            or not isinstance(self.valor, int)
            or not (0 <= self.valor <= 24)
        ):
            raise ValidationError("escore_sofa deve estar entre 0 e 24.")
