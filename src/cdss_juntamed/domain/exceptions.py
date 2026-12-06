"""Exceções especializadas da camada Domain (Regras R1–R8)."""

import re
from typing import Optional

_PADRAO_REGRA = re.compile(r"\b(R[1-8])\b", re.IGNORECASE)


def extrair_codigo_regra(message: str) -> Optional[str]:
    match = _PADRAO_REGRA.search(message or "")
    return match.group(1).upper() if match else None


class DomainError(Exception):
    """Erro base de domínio."""

    def __init__(
        self,
        message: str = "",
        status_code: Optional[int] = None,
        rule_code: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.rule_code = rule_code or extrair_codigo_regra(message)


class ValidationError(DomainError):
    """Erro de validação de entrada/invariante de domínio (HTTP 400)."""

    def __init__(self, message: str = "", rule_code: Optional[str] = None) -> None:
        super().__init__(message, status_code=400, rule_code=rule_code)


class NotFoundError(DomainError):
    """Entidade não encontrada no repositório (HTTP 404)."""

    def __init__(self, message: str = "", rule_code: Optional[str] = None) -> None:
        super().__init__(message, status_code=404, rule_code=rule_code)


class BusinessRuleError(DomainError):
    """Violação de regra clínica/negócio R1–R8 (HTTP 409)."""

    def __init__(self, message: str = "", rule_code: Optional[str] = None) -> None:
        codigo = (rule_code or extrair_codigo_regra(message) or "").upper() or None
        texto = message.strip()
        if codigo and texto and not texto.upper().startswith((codigo, f"REGRA {codigo}")):
            texto = f"Regra {codigo} violada: {texto}"
        super().__init__(texto, status_code=409, rule_code=codigo)


class ConflictError(DomainError):
    """Conflito de estado/unicidade no repositório (HTTP 409)."""

    def __init__(self, message: str = "", rule_code: Optional[str] = None) -> None:
        super().__init__(message, status_code=409, rule_code=rule_code)
