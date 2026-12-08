"""DTOs tipados de entrada e saída da camada Application (FN-01 a FN-10 + ETL)."""

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Optional


@dataclass(frozen=True)
class SincronizacaoCnesOutputDTO:
    unidades_salvas: int
    rejeitadas: int
    medicos_salvos: int = 0
    lotacoes_salvas: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AbrirAtendimentoInputDTO:
    subject_id: int
    crm: str
    co_cnes: str
    motivo_admissao: str = "ADMISSAO HOSPITALAR"
    hadm_id: Optional[int] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RegistrarExameInputDTO:
    hadm_id: int
    itemid: int
    item_name: Optional[str] = None
    valuenum: Optional[float] = None
    valueuom: str = "UNID_NAO_INFORMADA"
    charttime: Optional[datetime] = None
    flag_anormal: Optional[bool] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PrescreverInputDTO:
    hadm_id: int
    num_registro: str
    posologia: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PrescreverOutputDTO:
    status_prescricao: str
    alerta_renal: bool
    creatinina: Optional[float]
    nome_produto: Optional[str] = None
    categoria_risco_renal: Optional[str] = None
    mensagem_orientativa: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SofaResultadoDTO:
    hadm_id: int
    escore_sofa: int
    risco: str
    subescores: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ConvocarJuntaInputDTO:
    hadm_id: int
    hipotese_assistente: str
    agentes_ids: Optional[list[int]] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ParecerGeradoDTO:
    id_agente: int
    hipotese_diagnostica: str
    risco_detectado: str
    texto_parecer: str
    diretrizes_ids: list[int] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ResultadoEtlDTO:
    fonte: str
    staging_inseridos: int
    promovidos: int
    rejeitados: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
