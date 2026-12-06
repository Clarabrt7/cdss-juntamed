"""Schemas Pydantic (v2) para validação de entrada/saída na camada Controller."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


CategoriaRiscoRenal = Literal["BAIXO", "MODERADO", "ALTO"]
SituacaoRegistro = Literal["VALIDO", "INATIVO", "CANCELADO"]
RiscoDetectado = Literal["BAIXO", "MODERADO", "ALTO", "CRITICO"]
StatusSessao = Literal[
    "EM_ANALISE",
    "CONCLUIDA",
    "REQUER_VALIDACAO_MEDICA",
    "VALIDADA_MEDICO",
    "REQUER_REVISAO",
]


# Corpo Clínico e Unidades (CNES)


class UnidadeSaude(BaseModel):
    co_cnes: str = Field(..., min_length=1, max_length=10)
    no_fantasia: str = Field(..., min_length=1, max_length=200)
    codigo_municipio: str | None = Field(default=None, max_length=10)


class Medico(BaseModel):
    crm: str = Field(..., min_length=1, max_length=20)
    nome_medico: str = Field(..., min_length=1, max_length=150)
    especialidade: str = Field(default="CLINICA MEDICA", min_length=1, max_length=100)


class Lota(BaseModel):
    crm: str = Field(..., min_length=1, max_length=20)
    co_cnes: str = Field(..., min_length=1, max_length=10)


# Paciente e Atendimento (MIMIC-IV / Regras R1–R3)


class Paciente(BaseModel):
    subject_id: int = Field(..., gt=0)
    idade: int = Field(..., ge=0, le=130)
    genero: str = Field(default="NAO_INFORMADO", max_length=20)


class PacienteAlergia(BaseModel):
    subject_id: int = Field(..., gt=0)
    alergia: str = Field(..., min_length=1, max_length=120)


class CriarAtendimento(BaseModel):
    hadm_id: int | None = Field(default=None, gt=0)
    subject_id: int = Field(..., gt=0)
    crm: str = Field(..., min_length=1, max_length=20)
    co_cnes: str = Field(..., min_length=1, max_length=10)
    motivo_admissao: str = Field(
        default="ADMISSAO HOSPITALAR", min_length=5, max_length=500
    )


class Atendimento(BaseModel):
    hadm_id: int = Field(..., gt=0)
    subject_id: int = Field(..., gt=0)
    crm: str = Field(..., min_length=1, max_length=20)
    co_cnes: str = Field(..., min_length=1, max_length=10)
    admittime: datetime = Field(default_factory=datetime.now)
    dischtime: datetime | None = Field(default=None)
    motivo_admissao: str = Field(
        default="ADMISSAO HOSPITALAR", min_length=5, max_length=500
    )
    escore_sofa: int = Field(default=0, ge=0, le=24)


# Catálogo e Exames Clínicos (3FN / Regra R4)


class CatalogoExame(BaseModel):
    itemid: int = Field(..., gt=0)
    item_name: str = Field(..., min_length=1, max_length=150)
    valueuom_padrao: str = Field(default="UNID_NAO_INFORMADA", max_length=30)


class CriarExameClinico(BaseModel):
    itemid: int = Field(..., gt=0)
    item_name: str | None = Field(default=None, min_length=1, max_length=150)
    valuenum: float | None = Field(default=None)
    valueuom: str = Field(default="UNID_NAO_INFORMADA", max_length=30)
    charttime: datetime = Field(default_factory=datetime.now)
    flag_anormal: bool | None = Field(default=None)


class ExameClinico(BaseModel):
    hadm_id: int = Field(..., gt=0)
    seq_exame: int = Field(..., gt=0)
    itemid: int = Field(..., gt=0)
    valuenum: float | None = Field(default=None)
    valueuom: str = Field(default="UNID_NAO_INFORMADA", max_length=30)
    charttime: datetime = Field(default_factory=datetime.now)
    flag_anormal: bool = Field(default=False)


# Junta Médica Multiagente e Diretrizes CONITEC (Regras R5–R7)


class CriarSessaoJunta(BaseModel):
    hipotese_assistente: str = Field(..., min_length=3, max_length=500)
    agentes_ids: list[int] | None = Field(default=None)


class SessaoJunta(BaseModel):
    id_sessao: int = Field(..., gt=0)
    hadm_id: int = Field(..., gt=0)
    data_hora_abertura: datetime = Field(default_factory=datetime.now)
    status_sessao: StatusSessao = Field(default="CONCLUIDA")
    indice_discordancia: float = Field(default=0.0, ge=0.0, le=100.0)


class AgenteIA(BaseModel):
    id_agente: int = Field(..., gt=0)
    nome_agente: str = Field(..., min_length=1, max_length=120)
    tipo_agente: str = Field(..., min_length=1, max_length=60)


class ParecerAgente(BaseModel):
    id_sessao: int = Field(..., gt=0)
    num_parecer: int = Field(..., gt=0)
    id_agente: int = Field(..., gt=0)
    texto_parecer: str = Field(..., min_length=1)
    hipotese_diagnostica: str = Field(..., min_length=1, max_length=200)
    risco_detectado: RiscoDetectado


class DiretrizClinica(BaseModel):
    id_diretriz: int = Field(..., gt=0)
    titulo_protocolo: str = Field(..., min_length=1, max_length=250)
    url_protocolo: str = Field(
        default="https://www.gov.br/conitec/pt-br", max_length=500
    )


class Fundamenta(BaseModel):
    id_sessao: int = Field(..., gt=0)
    num_parecer: int = Field(..., gt=0)
    id_diretriz: int = Field(..., gt=0)


# Medicamentos e Prescrições (ANVISA / Regra R8)


class Medicamento(BaseModel):
    num_registro: str = Field(..., min_length=1, max_length=13)
    nome_produto: str = Field(..., min_length=1, max_length=200)
    categoria_risco_renal: CategoriaRiscoRenal = Field(default="BAIXO")
    situacao_registro: SituacaoRegistro = Field(default="VALIDO")


class CriarPrescricao(BaseModel):
    num_registro: str = Field(..., min_length=1, max_length=13)
    posologia: str = Field(..., min_length=1, max_length=200)


class Prescreve(BaseModel):
    hadm_id: int = Field(..., gt=0)
    num_registro: str = Field(..., min_length=1, max_length=13)
    data_prescricao: datetime = Field(default_factory=datetime.now)
    posologia: str = Field(..., min_length=1, max_length=200)
    alerta_renal: bool = Field(default=False)


# Auditoria ETL


class EtlAuditLog(BaseModel):
    id_log: int = Field(..., gt=0)
    data_hora: datetime = Field(default_factory=datetime.now)
    fonte: str = Field(..., min_length=1, max_length=50)
    registro_bruto: str = Field(...)
    motivo_rejeicao: str = Field(..., min_length=1)
