from pydantic import BaseModel, Field
from datetime import datetime

class UnidadeSaude(BaseModel):
    co_cnes: str = Field(..., max_length=10)
    no_fantasia: str = Field(..., max_length=200)
    codigo_municipio: str | None = Field(default=None, max_length=10)


class Medico(BaseModel):
    crm: str = Field(..., max_length=20)
    nome_medico: str = Field(..., max_length=150)
    especialidade: str = Field(default="CLINICA MEDICA", max_length=100)


class Lota(BaseModel):
    crm: str = Field(..., max_length=20)
    co_cnes: str = Field(..., max_length=10)


class Paciente(BaseModel):
    subject_id: int = Field(...)
    idade: int = Field(..., ge=0, le=130)
    genero: str = Field(default="NAO_INFORMADO", max_length=20)


class PacienteAlergia(BaseModel):
    subject_id: int = Field(...)
    alergia: str = Field(..., max_length=120)

class CriarAtendimento(BaseModel):
    hadm_id: int = Field(...,gt=0)
    subject_id: int = Field(...)
    crm: str = Field(..., max_length=20)
    co_cnes: str = Field(..., max_length=10)

class Atendimento(BaseModel):
    hadm_id: int = Field(...,gt=0)
    subject_id: int = Field(...)
    crm: str = Field(..., max_length=20)
    co_cnes: str = Field(..., max_length=10)
    admittime: datetime = Field(datetime.now())
    dischtime: datetime = Field(datetime.now())
    motivo_admissao:str = Field('ADMISSAO HOSPITALAR', max_length=500)
    escore_sofa:int = Field(0)

class CatalogoExame(BaseModel):
    itemid: int = Field()
    item_nome: str = Field(..., max_length=150)
    valueuom_padrao: str = Field("Unid não informada", max_length=30)

class ExameClinico(BaseModel):
    hadm_id: int = Field()
    seq_exame: int = Field()
    itemid: int = Field()
    valuenum: int = Field(..., max_length=10)
    valueuom: str = Field("Unid nao informado", max_length=30)
    charttime: datetime = Field(datetime.now())
    flag_anormal: bool = Field(False)


class SessaoJunta(BaseModel):
    