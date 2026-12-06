"""Entidades de domínio tipadas do CDSS-JuntaMed."""

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Optional

from .exceptions import ValidationError
from .value_objects import (
    CategoriaRiscoRenal,
    CoCnes,
    Crm,
    EscoreSofa,
    Idade,
    MotivoAdmissao,
    NumRegistroAnvisa,
    RiscoDetectado,
    SituacaoRegistro,
    StatusSessao,
    validar_id_positivo,
)


@dataclass(frozen=True)
class UnidadeSaude:
    co_cnes: str
    no_fantasia: str
    codigo_municipio: Optional[str] = None

    def __post_init__(self) -> None:
        CoCnes(self.co_cnes)
        nome = (self.no_fantasia or "").strip()
        if not (1 <= len(nome) <= 200):
            raise ValidationError("no_fantasia é obrigatório (1 a 200 caracteres).")
        object.__setattr__(self, "co_cnes", self.co_cnes.strip())
        object.__setattr__(self, "no_fantasia", nome)
        if self.codigo_municipio is not None:
            mun = self.codigo_municipio.strip() or None
            object.__setattr__(self, "codigo_municipio", mun)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Medico:
    crm: str
    nome_medico: str
    especialidade: str = "CLINICA MEDICA"

    def __post_init__(self) -> None:
        crm_vo = Crm(self.crm)
        nome = (self.nome_medico or "").strip()
        if not (2 <= len(nome) <= 150):
            raise ValidationError("nome_medico é obrigatório (2 a 150 caracteres).")
        esp = (self.especialidade or "CLINICA MEDICA").strip()[:100]
        object.__setattr__(self, "crm", crm_vo.valor)
        object.__setattr__(self, "nome_medico", nome)
        object.__setattr__(self, "especialidade", esp)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Lota:
    crm: str
    co_cnes: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "crm", Crm(self.crm).valor)
        object.__setattr__(self, "co_cnes", CoCnes(self.co_cnes).valor)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Paciente:
    subject_id: int
    idade: int
    genero: str = "NAO_INFORMADO"

    def __post_init__(self) -> None:
        validar_id_positivo(self.subject_id, "subject_id")
        Idade(self.idade)
        gen = (self.genero or "NAO_INFORMADO").strip()[:20] or "NAO_INFORMADO"
        object.__setattr__(self, "genero", gen)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PacienteAlergia:
    subject_id: int
    alergia: str

    def __post_init__(self) -> None:
        validar_id_positivo(self.subject_id, "subject_id")
        limpa = (self.alergia or "").strip()
        if not (1 <= len(limpa) <= 120):
            raise ValidationError("alergia deve ter entre 1 e 120 caracteres.")
        object.__setattr__(self, "alergia", limpa)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Atendimento:
    hadm_id: int
    subject_id: int
    crm: str
    co_cnes: str
    admittime: datetime
    motivo_admissao: str = "ADMISSAO HOSPITALAR"
    dischtime: Optional[datetime] = None
    escore_sofa: int = 0

    def __post_init__(self) -> None:
        validar_id_positivo(self.hadm_id, "hadm_id")
        validar_id_positivo(self.subject_id, "subject_id")
        object.__setattr__(self, "crm", Crm(self.crm).valor)
        object.__setattr__(self, "co_cnes", CoCnes(self.co_cnes).valor)
        object.__setattr__(
            self, "motivo_admissao", MotivoAdmissao(self.motivo_admissao).valor
        )
        EscoreSofa(self.escore_sofa)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CatalogoExame:
    itemid: int
    item_name: str
    valueuom_padrao: str = "UNID_NAO_INFORMADA"

    def __post_init__(self) -> None:
        validar_id_positivo(self.itemid, "itemid")
        nome = (self.item_name or "").strip()
        if not (1 <= len(nome) <= 150):
            raise ValidationError("item_name é obrigatório (1 a 150 caracteres).")
        uom = (self.valueuom_padrao or "UNID_NAO_INFORMADA").strip()[:30]
        object.__setattr__(self, "item_name", nome)
        object.__setattr__(self, "valueuom_padrao", uom or "UNID_NAO_INFORMADA")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ExameClinico:
    hadm_id: int
    seq_exame: int
    itemid: int
    charttime: datetime
    valuenum: Optional[float] = None
    valueuom: str = "UNID_NAO_INFORMADA"
    flag_anormal: bool = False

    def __post_init__(self) -> None:
        validar_id_positivo(self.hadm_id, "hadm_id")
        validar_id_positivo(self.seq_exame, "seq_exame")
        validar_id_positivo(self.itemid, "itemid")
        uom = (self.valueuom or "UNID_NAO_INFORMADA").strip()[:30]
        object.__setattr__(self, "valueuom", uom or "UNID_NAO_INFORMADA")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DiretrizClinica:
    id_diretriz: int
    titulo_protocolo: str
    url_protocolo: str = "https://www.gov.br/conitec/pt-br"

    def __post_init__(self) -> None:
        validar_id_positivo(self.id_diretriz, "id_diretriz")
        titulo = (self.titulo_protocolo or "").strip()
        if not (1 <= len(titulo) <= 250):
            raise ValidationError("titulo_protocolo é obrigatório.")
        object.__setattr__(self, "titulo_protocolo", titulo)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AgenteIA:
    id_agente: int
    nome_agente: str
    tipo_agente: str

    def __post_init__(self) -> None:
        validar_id_positivo(self.id_agente, "id_agente")
        if not (self.nome_agente or "").strip() or not (self.tipo_agente or "").strip():
            raise ValidationError("nome_agente e tipo_agente são obrigatórios.")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ParecerAgente:
    id_sessao: int
    num_parecer: int
    id_agente: int
    texto_parecer: str
    hipotese_diagnostica: str
    risco_detectado: RiscoDetectado
    diretrizes_ids: tuple[int, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        validar_id_positivo(self.id_sessao, "id_sessao")
        validar_id_positivo(self.num_parecer, "num_parecer")
        validar_id_positivo(self.id_agente, "id_agente")
        if not (self.texto_parecer or "").strip():
            raise ValidationError("texto_parecer é obrigatório.")
        if not (self.hipotese_diagnostica or "").strip():
            raise ValidationError("hipotese_diagnostica é obrigatória.")
        risco = (
            self.risco_detectado
            if isinstance(self.risco_detectado, RiscoDetectado)
            else RiscoDetectado(str(self.risco_detectado).strip().upper())
        )
        object.__setattr__(self, "risco_detectado", risco)

    def to_dict(self) -> dict[str, Any]:
        dados = asdict(self)
        dados["risco_detectado"] = self.risco_detectado.value
        return dados


@dataclass(frozen=True)
class SessaoJunta:
    id_sessao: int
    hadm_id: int
    data_hora_abertura: datetime
    status_sessao: StatusSessao = StatusSessao.CONCLUIDA
    indice_discordancia: float = 0.0

    def __post_init__(self) -> None:
        validar_id_positivo(self.id_sessao, "id_sessao")
        validar_id_positivo(self.hadm_id, "hadm_id")
        if not (0.0 <= float(self.indice_discordancia) <= 100.0):
            raise ValidationError("indice_discordancia deve estar entre 0 e 100.")
        status_enum = (
            self.status_sessao
            if isinstance(self.status_sessao, StatusSessao)
            else StatusSessao(str(self.status_sessao).strip().upper())
        )
        object.__setattr__(self, "status_sessao", status_enum)

    def to_dict(self) -> dict[str, Any]:
        dados = asdict(self)
        dados["status_sessao"] = self.status_sessao.value
        return dados


@dataclass(frozen=True)
class Medicamento:
    num_registro: str
    nome_produto: str
    categoria_risco_renal: CategoriaRiscoRenal = CategoriaRiscoRenal.BAIXO
    situacao_registro: SituacaoRegistro = SituacaoRegistro.VALIDO

    def __post_init__(self) -> None:
        reg = NumRegistroAnvisa(self.num_registro).valor
        nome = (self.nome_produto or "").strip()
        if not (1 <= len(nome) <= 200):
            raise ValidationError("nome_produto é obrigatório (1 a 200 caracteres).")
        risco = (
            self.categoria_risco_renal
            if isinstance(self.categoria_risco_renal, CategoriaRiscoRenal)
            else CategoriaRiscoRenal(str(self.categoria_risco_renal).strip().upper())
        )
        sit = (
            self.situacao_registro
            if isinstance(self.situacao_registro, SituacaoRegistro)
            else SituacaoRegistro(str(self.situacao_registro).strip().upper())
        )
        object.__setattr__(self, "num_registro", reg)
        object.__setattr__(self, "nome_produto", nome)
        object.__setattr__(self, "categoria_risco_renal", risco)
        object.__setattr__(self, "situacao_registro", sit)

    def to_dict(self) -> dict[str, Any]:
        dados = asdict(self)
        dados["categoria_risco_renal"] = self.categoria_risco_renal.value
        dados["situacao_registro"] = self.situacao_registro.value
        return dados


@dataclass(frozen=True)
class Prescricao:
    hadm_id: int
    num_registro: str
    data_prescricao: datetime
    posologia: str
    alerta_renal: bool = False

    def __post_init__(self) -> None:
        validar_id_positivo(self.hadm_id, "hadm_id")
        object.__setattr__(self, "num_registro", NumRegistroAnvisa(self.num_registro).valor)
        pos = (self.posologia or "").strip()
        if not (1 <= len(pos) <= 200):
            raise ValidationError("posologia é obrigatória (1 a 200 caracteres).")
        object.__setattr__(self, "posologia", pos)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EtlAuditLog:
    id_log: int
    data_hora: datetime
    fonte: str
    registro_bruto: str
    motivo_rejeicao: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
