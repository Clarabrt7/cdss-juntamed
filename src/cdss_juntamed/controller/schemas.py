"""Schemas Pydantic (v2) para validação de entrada/saída na camada Controller."""

from datetime import datetime
from typing import Literal

from pydantic import AliasChoices, BaseModel, Field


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
    tempo_permanencia_horas: float | None = Field(default=None, ge=0.0)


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
    hipotese_assistente: str = Field(
        ...,
        min_length=3,
        max_length=500,
        validation_alias=AliasChoices("hipotese_assistente", "hipotese"),
    )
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


# ---------------------------------------------------------------------------
# Schemas de Response e Contratos Auxiliares HTTP
# ---------------------------------------------------------------------------


class ErroResponse(BaseModel):
    erro: str
    regra: str | None = None


class HealthResponse(BaseModel):
    status: str
    db_backend: str


class ListaUnidadesResponse(BaseModel):
    unidades: list[UnidadeSaude]


class SincronizacaoCnesResponse(BaseModel):
    unidades_salvas: int = Field(..., ge=0)
    rejeitadas: int = Field(..., ge=0)
    medicos_salvos: int = Field(default=0, ge=0)
    lotacoes_salvas: int = Field(default=0, ge=0)


class CorpoClinicoItem(BaseModel):
    crm: str
    nome_medico: str
    especialidade: str
    co_cnes: str
    no_fantasia: str
    codigo_municipio: str | None = None


class ListaCorpoClinicoResponse(BaseModel):
    corpo_clinico: list[CorpoClinicoItem]


class HistoricoPacienteResponse(BaseModel):
    paciente: Paciente
    alergias: list[str] = Field(default_factory=list)
    atendimentos: list[Atendimento] = Field(default_factory=list)


class ListaAtendimentosResponse(BaseModel):
    atendimentos: list[Atendimento]


class RegistrarExameResponse(BaseModel):
    hadm_id: int = Field(..., gt=0)
    seq_exame: int = Field(..., gt=0)
    flag_anormal: bool


class ExameCriticoItem(BaseModel):
    seq_exame: int = Field(..., gt=0)
    itemid: int = Field(..., gt=0)
    item_name: str = Field(..., min_length=1, max_length=150)
    valuenum: float | None = Field(default=None)
    valueuom: str = Field(default="UNID_NAO_INFORMADA", max_length=30)
    charttime: datetime
    flag_anormal: bool = Field(default=False)


class ListaExamesCriticosResponse(BaseModel):
    ok: bool = True
    exames: list[ExameCriticoItem] = Field(default_factory=list)
    erro: str | None = None
    regra: str | None = None


class SofaResponse(BaseModel):
    hadm_id: int = Field(..., gt=0)
    escore_sofa: int = Field(..., ge=0, le=24)
    risco: RiscoDetectado | None = None
    subescores: dict[str, int] = Field(default_factory=dict)


class ListaMedicamentosResponse(BaseModel):
    medicamentos: list[Medicamento]


class ListaPrescricoesResponse(BaseModel):
    prescricoes: list[Prescreve]


class PrescricaoResponse(BaseModel):
    ok: bool = True
    status_prescricao: str | None = None
    alerta_renal: bool | None = None
    creatinina: float | None = None
    nome_produto: str | None = None
    categoria_risco_renal: CategoriaRiscoRenal | None = None
    mensagem_orientativa: str | None = None
    erro: str | None = None
    regra: str | None = None


class ParecerDetalhadoItem(BaseModel):
    num_parecer: int = Field(..., gt=0)
    id_agente: int | None = None
    nome_agente: str
    tipo_agente: str
    hipotese_diagnostica: str
    risco_detectado: RiscoDetectado
    texto_parecer: str
    diretrizes: list[DiretrizClinica] = Field(default_factory=list)


class SessaoJuntaResponse(BaseModel):
    sessao: SessaoJunta
    alerta_vies_ancoragem: bool = False
    pareceres: list[ParecerDetalhadoItem] = Field(default_factory=list)
    modo_ia: str | None = None


class ListaSessoesJuntaResponse(BaseModel):
    sessoes: list[SessaoJunta]


class ValidarJuntaRequest(BaseModel):
    validado_por_crm: str | None = Field(default=None, min_length=1, max_length=20)
    observacao: str | None = Field(default=None, max_length=500)


class ListaDiretrizesResponse(BaseModel):
    diretrizes: list[DiretrizClinica]


class ListaAuditLogResponse(BaseModel):
    registros: list[EtlAuditLog]


class CarregarEtlRequest(BaseModel):
    modo: Literal["auto", "web", "local", "demo"] = Field(default="auto")
    baixar_fontes: bool = Field(default=False)
    limite_anvisa: int = Field(default=250, ge=1, le=2000)
    limite_pacientes: int = Field(default=25, ge=1, le=200)
    limite_exames: int = Field(default=300, ge=1, le=5000)


class EtapaEtlResumo(BaseModel):
    fonte: str
    staging_inseridos: int = Field(..., ge=0)
    promovidos: int = Field(..., ge=0)
    rejeitados: int = Field(..., ge=0)
    detalhes: dict | None = None


class CarregarEtlResponse(BaseModel):
    modo: str
    cnes: EtapaEtlResumo
    anvisa: EtapaEtlResumo
    mimic: EtapaEtlResumo
    sofa_recalculados: int = Field(..., ge=0)
    total_rejeicoes: int = Field(..., ge=0)
