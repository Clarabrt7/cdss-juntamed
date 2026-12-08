"""Serviço ETL do PhysioNet MIMIC-IV Clinical Demo (1FN alergias, 3FN catalogo_exame, deduplicação)."""

from __future__ import annotations

import csv
from datetime import datetime
import gzip
import json
import logging
from pathlib import Path
import re
from typing import Optional

import requests

from cdss_juntamed.domain import (
    DomainError,
    Idade,
    avaliar_flag_anormal,
    validar_id_positivo,
)

logger = logging.getLogger(__name__)

MIMIC_DEMO_BASE_URL = "https://physionet.org/files/mimic-iv-demo/2.2/hosp"
_MIMIC_ARQUIVOS = ("patients.csv.gz", "admissions.csv.gz", "d_labitems.csv.gz", "labevents.csv.gz")

_CATALOGO_BASE: dict[int, tuple[str, str]] = {
    50912: ("Creatinine", "mg/dL"),
    50813: ("Lactate", "mmol/L"),
    51265: ("Platelet Count", "K/uL"),
    50885: ("Bilirubin, Total", "mg/dL"),
    51301: ("White Blood Cells", "K/uL"),
    50971: ("Potassium", "mEq/L"),
    50983: ("Sodium", "mEq/L"),
    51006: ("Urea Nitrogen", "mg/dL"),
}

_ALERGIAS_DEMO_POR_MOD = [
    "Penicilina; Contraste Iodado",
    "Dipirona",
    "Sulfonamidas; AINEs",
    "",
    "Amoxicilina; Latéx",
    "Cefalosporinas",
]


def _abrir_csv(caminho: Path):
    if caminho.suffix.lower() == ".gz":
        return gzip.open(caminho, mode="rt", encoding="utf-8", errors="replace", newline="")
    return caminho.open(mode="r", encoding="utf-8-sig", errors="replace", newline="")


def _localizar_arquivo(diretorio: Path, nome_base: str) -> Optional[Path]:
    candidatos = [
        diretorio / f"{nome_base}.csv",
        diretorio / f"{nome_base}.csv.gz",
        diretorio / "hosp" / f"{nome_base}.csv",
        diretorio / "hosp" / f"{nome_base}.csv.gz",
    ]
    for path in candidatos:
        if path.exists() and path.stat().st_size > 0:
            return path
    return None


def _explodir_alergias_1fn(texto: str) -> list[str]:
    if not texto or not texto.strip():
        return []
    partes = re.split(r"[;,|/]+", texto)
    vistos: set[str] = set()
    saida: list[str] = []
    for p in partes:
        limpa = p.strip()[:120]
        chave = limpa.lower()
        if limpa and chave not in vistos:
            vistos.add(chave)
            saida.append(limpa)
    return saida


def _converter_decimal(valor: str) -> tuple[Optional[float], bool]:
    """Converte string numérica (incluindo vírgula decimal) para float. Retorna (valor, valido)."""
    if valor is None:
        return None, True
    limpo = str(valor).strip()
    if not limpo or limpo.lower() in ("nan", "null", "none", "___"):
        return None, True
    try:
        return float(limpo.replace(",", ".")), True
    except ValueError:
        return None, False


def _normalizar_genero(valor: str) -> str:
    g = (valor or "").strip().upper()
    if g in ("M", "MASC", "MASCULINO", "MALE"):
        return "M"
    if g in ("F", "FEM", "FEMININO", "FEMALE"):
        return "F"
    return "NAO_INFORMADO"


def _construir_coorte_demo(lotacoes: list[dict]) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
    """Coorte clínica realista compatível com MIMIC-IV Demo v2.2 para uso offline/reprodutível."""
    if not lotacoes:
        return [], [], [], []

    def _lot(idx: int) -> dict:
        return lotacoes[idx % len(lotacoes)]

    pacientes_brutos = [
        {"subject_id": 10000032, "idade": 68, "genero": "F", "alergias_brutas": "Penicilina; Contraste Iodado"},
        {"subject_id": 10001217, "idade": 74, "genero": "M", "alergias_brutas": "Sulfonamidas; AINEs"},
        {"subject_id": 10002428, "idade": 59, "genero": "F", "alergias_brutas": "Dipirona"},
        {"subject_id": 10003400, "idade": 81, "genero": "M", "alergias_brutas": "Amoxicilina"},
        {"subject_id": 10004457, "idade": 47, "genero": "F", "alergias_brutas": ""},
        {"subject_id": 10005817, "idade": 63, "genero": "M", "alergias_brutas": "Cefalosporinas; Vancomicina"},
        # Registro propositalmente inválido para demonstrar trilha em etl_audit_log
        {"subject_id": 10009999, "idade": 185, "genero": "M", "alergias_brutas": "Penicilina"},
    ]

    atendimentos_brutos = [
        {
            "hadm_id": 22595853,
            "subject_id": 10000032,
            "crm": _lot(0)["crm"],
            "co_cnes": _lot(0)["co_cnes"],
            "admittime": "2026-11-20T08:15:00",
            "dischtime": None,
            "motivo_admissao": "SEPSE DE FOCO URINARIO E DISFUNCAO RENAL EM UTI",
        },
        {
            "hadm_id": 22841357,
            "subject_id": 10000032,
            "crm": _lot(1)["crm"],
            "co_cnes": _lot(1)["co_cnes"],
            "admittime": "2026-09-10T14:20:00",
            "dischtime": "2026-09-14T10:50:00",
            "motivo_admissao": "PIELONEFRITE AGUDA COM NECESSIDADE DE ANTIBIOTICOTERAPIA IV",
        },
        {
            "hadm_id": 24597018,
            "subject_id": 10001217,
            "crm": _lot(1)["crm"],
            "co_cnes": _lot(1)["co_cnes"],
            "admittime": "2026-11-22T21:40:00",
            "dischtime": None,
            "motivo_admissao": "CHOQUE SEPTICO PULMONAR COM HIPERLACTATEMIA E IRA",
        },
        {
            "hadm_id": 28662225,
            "subject_id": 10002428,
            "crm": _lot(2)["crm"],
            "co_cnes": _lot(2)["co_cnes"],
            "admittime": "2026-11-25T06:30:00",
            "dischtime": None,
            "motivo_admissao": "PNEUMONIA NOSOCOMIAL EM MONITORAMENTO DE TERAPIA INTENSIVA",
        },
        {
            "hadm_id": 29483621,
            "subject_id": 10003400,
            "crm": _lot(3)["crm"],
            "co_cnes": _lot(3)["co_cnes"],
            "admittime": "2026-11-26T11:10:00",
            "dischtime": None,
            "motivo_admissao": "INSUFICIENCIA RENAL AGUDA SOBREPOSTA A DOENCA RENAL CRONICA",
        },
        {
            "hadm_id": 25559382,
            "subject_id": 10004457,
            "crm": _lot(4)["crm"],
            "co_cnes": _lot(4)["co_cnes"],
            "admittime": "2026-11-27T09:00:00",
            "dischtime": None,
            "motivo_admissao": "OBSERVACAO POS-OPERATORIA ESTAVEL EM ENFERMARIA CLINICA",
        },
        {
            "hadm_id": 20626031,
            "subject_id": 10005817,
            "crm": _lot(5)["crm"],
            "co_cnes": _lot(5)["co_cnes"],
            "admittime": "2026-11-28T17:45:00",
            "dischtime": None,
            "motivo_admissao": "COLANGITE AGUDA GRAVE COM PLAQUETOPENIA E ICTERICIA",
        },
    ]

    exames_brutos = [
        # hadm_id 22595853 — Sepse urinária + disfunção renal (Creatinina > 1.5 dispara alerta renal na Spec 3)
        {"hadm_id": 22595853, "itemid": 50912, "item_name": "Creatinine", "valuenum": "2,40", "valueuom": "mg/dL", "charttime": "2026-11-20T09:00:00"},
        {"hadm_id": 22595853, "itemid": 50912, "item_name": "Creatinine", "valuenum": "2,85", "valueuom": "mg/dL", "charttime": "2026-11-21T07:30:00"},
        # Duplicata exata para testar deduplicação
        {"hadm_id": 22595853, "itemid": 50912, "item_name": "Creatinine", "valuenum": "2,85", "valueuom": "mg/dL", "charttime": "2026-11-21T07:30:00"},
        {"hadm_id": 22595853, "itemid": 50813, "item_name": "Lactate", "valuenum": "3,40", "valueuom": "mmol/L", "charttime": "2026-11-21T07:35:00"},
        {"hadm_id": 22595853, "itemid": 51265, "item_name": "Platelet Count", "valuenum": "92", "valueuom": "K/uL", "charttime": "2026-11-21T07:40:00"},
        {"hadm_id": 22595853, "itemid": 50885, "item_name": "Bilirubin, Total", "valuenum": "1,60", "valueuom": "mg/dL", "charttime": "2026-11-21T07:45:00"},
        {"hadm_id": 22595853, "itemid": 51301, "item_name": "White Blood Cells", "valuenum": "18,4", "valueuom": "K/uL", "charttime": "2026-11-21T07:50:00"},
        {"hadm_id": 22595853, "itemid": 50971, "item_name": "Potassium", "valuenum": "4,8", "valueuom": "mEq/L", "charttime": "2026-11-21T07:55:00"},
        # hadm_id 24597018 — Choque séptico grave (SOFA muito alto)
        {"hadm_id": 24597018, "itemid": 50912, "item_name": "Creatinine", "valuenum": "4,10", "valueuom": "mg/dL", "charttime": "2026-11-23T06:00:00"},
        {"hadm_id": 24597018, "itemid": 50813, "item_name": "Lactate", "valuenum": "5,20", "valueuom": "mmol/L", "charttime": "2026-11-23T06:05:00"},
        {"hadm_id": 24597018, "itemid": 51265, "item_name": "Platelet Count", "valuenum": "42", "valueuom": "K/uL", "charttime": "2026-11-23T06:10:00"},
        {"hadm_id": 24597018, "itemid": 50885, "item_name": "Bilirubin, Total", "valuenum": "2,90", "valueuom": "mg/dL", "charttime": "2026-11-23T06:15:00"},
        {"hadm_id": 24597018, "itemid": 51301, "item_name": "White Blood Cells", "valuenum": "23,5", "valueuom": "K/uL", "charttime": "2026-11-23T06:20:00"},
        # hadm_id 28662225 — Pneumonia nosocomial (moderado)
        {"hadm_id": 28662225, "itemid": 50912, "item_name": "Creatinine", "valuenum": "1,10", "valueuom": "mg/dL", "charttime": "2026-11-25T10:00:00"},
        {"hadm_id": 28662225, "itemid": 50813, "item_name": "Lactate", "valuenum": "2,30", "valueuom": "mmol/L", "charttime": "2026-11-25T10:05:00"},
        {"hadm_id": 28662225, "itemid": 51265, "item_name": "Platelet Count", "valuenum": "140", "valueuom": "K/uL", "charttime": "2026-11-25T10:10:00"},
        {"hadm_id": 28662225, "itemid": 51301, "item_name": "White Blood Cells", "valuenum": "15,2", "valueuom": "K/uL", "charttime": "2026-11-25T10:15:00"},
        # hadm_id 29483621 — IRA grave isolada
        {"hadm_id": 29483621, "itemid": 50912, "item_name": "Creatinine", "valuenum": "5,40", "valueuom": "mg/dL", "charttime": "2026-11-26T14:00:00"},
        {"hadm_id": 29483621, "itemid": 50813, "item_name": "Lactate", "valuenum": "1,40", "valueuom": "mmol/L", "charttime": "2026-11-26T14:05:00"},
        {"hadm_id": 29483621, "itemid": 51265, "item_name": "Platelet Count", "valuenum": "210", "valueuom": "K/uL", "charttime": "2026-11-26T14:10:00"},
        # hadm_id 25559382 — Paciente estável (sem alerta renal)
        {"hadm_id": 25559382, "itemid": 50912, "item_name": "Creatinine", "valuenum": "0,85", "valueuom": "mg/dL", "charttime": "2026-11-27T11:00:00"},
        {"hadm_id": 25559382, "itemid": 50813, "item_name": "Lactate", "valuenum": "1,10", "valueuom": "mmol/L", "charttime": "2026-11-27T11:05:00"},
        {"hadm_id": 25559382, "itemid": 51265, "item_name": "Platelet Count", "valuenum": "265", "valueuom": "K/uL", "charttime": "2026-11-27T11:10:00"},
        {"hadm_id": 25559382, "itemid": 51301, "item_name": "White Blood Cells", "valuenum": "7,8", "valueuom": "K/uL", "charttime": "2026-11-27T11:15:00"},
        # hadm_id 20626031 — Colangite com hiperbilirrubinemia + plaquetopenia
        {"hadm_id": 20626031, "itemid": 50912, "item_name": "Creatinine", "valuenum": "1,95", "valueuom": "mg/dL", "charttime": "2026-11-28T19:00:00"},
        {"hadm_id": 20626031, "itemid": 50885, "item_name": "Bilirubin, Total", "valuenum": "7,40", "valueuom": "mg/dL", "charttime": "2026-11-28T19:05:00"},
        {"hadm_id": 20626031, "itemid": 51265, "item_name": "Platelet Count", "valuenum": "68", "valueuom": "K/uL", "charttime": "2026-11-28T19:10:00"},
        {"hadm_id": 20626031, "itemid": 50813, "item_name": "Lactate", "valuenum": "2,90", "valueuom": "", "charttime": "2026-11-28T19:15:00"},
        # Registro propositalmente corrompido (valuenum não numérico) para testar etl_audit_log
        {"hadm_id": 20626031, "itemid": 50912, "item_name": "Creatinine", "valuenum": "ERRO_SENSOR", "valueuom": "mg/dL", "charttime": "2026-11-28T19:20:00"},
    ]

    return _higienizar_lote_mimic(pacientes_brutos, atendimentos_brutos, exames_brutos)


def _higienizar_lote_mimic(
    pacientes_brutos: list[dict],
    atendimentos_brutos: list[dict],
    exames_brutos: list[dict],
) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
    rejeicoes: list[dict] = []

    pacientes_validos: list[dict] = []
    subjects_validos: set[int] = set()
    for p in pacientes_brutos:
        try:
            sid = validar_id_positivo(int(p.get("subject_id") or 0), "subject_id")
            idade = Idade(int(p.get("idade"))).valor
            genero = _normalizar_genero(str(p.get("genero") or ""))
            alergias_brutas = str(p.get("alergias_brutas") or "")
            alergias = p.get("alergias") if isinstance(p.get("alergias"), list) else _explodir_alergias_1fn(alergias_brutas)
            if sid not in subjects_validos:
                subjects_validos.add(sid)
                pacientes_validos.append(
                    {
                        "subject_id": sid,
                        "idade": idade,
                        "genero": genero,
                        "alergias": alergias,
                        "alergias_brutas": alergias_brutas,
                    }
                )
        except (DomainError, TypeError, ValueError) as exc:
            rejeicoes.append(
                {
                    "registro_bruto": json.dumps(p, ensure_ascii=False, default=str),
                    "motivo_rejeicao": f"Paciente MIMIC-IV rejeitado: {exc}",
                }
            )

    atendimentos_validos: list[dict] = []
    hadms_validos: set[int] = set()
    for a in atendimentos_brutos:
        try:
            hadm_id = validar_id_positivo(int(a.get("hadm_id") or 0), "hadm_id")
            sid = validar_id_positivo(int(a.get("subject_id") or 0), "subject_id")
            if sid not in subjects_validos:
                raise ValueError(f"subject_id {sid} ausente nos pacientes válidos (R2).")
            crm = str(a.get("crm") or "").strip()
            co_cnes = str(a.get("co_cnes") or "").strip()
            if not crm or not co_cnes:
                raise ValueError("crm ou co_cnes ausente no atendimento (R1/R3).")
            admittime = str(a.get("admittime") or datetime.now().isoformat())
            dischtime = a.get("dischtime") or None
            motivo = str(a.get("motivo_admissao") or "ADMISSAO HOSPITALAR").strip()[:500]
            if len(motivo) < 5:
                motivo = "ADMISSAO HOSPITALAR"
            if hadm_id not in hadms_validos:
                hadms_validos.add(hadm_id)
                atendimentos_validos.append(
                    {
                        "hadm_id": hadm_id,
                        "subject_id": sid,
                        "crm": crm,
                        "co_cnes": co_cnes,
                        "admittime": admittime,
                        "dischtime": dischtime,
                        "motivo_admissao": motivo,
                    }
                )
        except (DomainError, TypeError, ValueError) as exc:
            rejeicoes.append(
                {
                    "registro_bruto": json.dumps(a, ensure_ascii=False, default=str),
                    "motivo_rejeicao": f"Atendimento MIMIC-IV rejeitado: {exc}",
                }
            )

    exames_validos: list[dict] = []
    chaves_dedup: set[tuple[int, int, str]] = set()
    for ex in exames_brutos:
        try:
            hadm_raw = ex.get("hadm_id")
            if not hadm_raw:
                raise ValueError("hadm_id ausente no exame (R4).")
            hadm_id = validar_id_positivo(int(hadm_raw), "hadm_id")
            if hadm_id not in hadms_validos:
                continue
            itemid = validar_id_positivo(int(ex.get("itemid") or 0), "itemid")
            charttime = str(ex.get("charttime") or "").strip()
            if not charttime:
                raise ValueError("charttime ausente no exame.")

            valuenum, numerico_ok = _converter_decimal(str(ex.get("valuenum") or ""))
            if not numerico_ok:
                raise ValueError(f"valuenum não numérico: '{ex.get('valuenum')}'.")

            chave = (hadm_id, itemid, charttime)
            if chave in chaves_dedup:
                continue
            chaves_dedup.add(chave)

            nome_padrao, unid_padrao = _CATALOGO_BASE.get(
                itemid, (f"Exame {itemid}", "UNID_NAO_INFORMADA")
            )
            item_name = str(ex.get("item_name") or nome_padrao).strip()[:150] or nome_padrao
            valueuom = str(ex.get("valueuom") or "").strip()[:30] or unid_padrao
            flag_anormal = avaliar_flag_anormal(itemid, valuenum)

            exames_validos.append(
                {
                    "hadm_id": hadm_id,
                    "itemid": itemid,
                    "item_name": item_name,
                    "valuenum": valuenum,
                    "valueuom": valueuom,
                    "charttime": charttime,
                    "flag_anormal": flag_anormal,
                }
            )
        except (DomainError, TypeError, ValueError) as exc:
            rejeicoes.append(
                {
                    "registro_bruto": json.dumps(ex, ensure_ascii=False, default=str),
                    "motivo_rejeicao": f"Exame MIMIC-IV rejeitado: {exc}",
                }
            )

    return pacientes_validos, atendimentos_validos, exames_validos, rejeicoes


class MimicEtlService:
    """Lê e higieniza a base pública PhysioNet MIMIC-IV Clinical Demo v2.2."""

    def __init__(
        self,
        mimic_dir: str | Path = "data/raw/mimic-iv-demo",
        base_url: str = MIMIC_DEMO_BASE_URL,
        timeout: int = 45,
    ) -> None:
        self._mimic_dir = Path(mimic_dir)
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    def baixar_demo_physionet(self) -> Path:
        """Baixa os 4 arquivos públicos do PhysioNet MIMIC-IV Demo v2.2 (.csv.gz)."""
        destino = self._mimic_dir / "hosp"
        destino.mkdir(parents=True, exist_ok=True)
        for arquivo in _MIMIC_ARQUIVOS:
            alvo = destino / arquivo
            if alvo.exists() and alvo.stat().st_size > 0:
                continue
            url = f"{self._base_url}/{arquivo}"
            resp = requests.get(url, timeout=self._timeout, stream=True)
            resp.raise_for_status()
            with alvo.open("wb") as fh:
                for chunk in resp.iter_content(chunk_size=65536):
                    if chunk:
                        fh.write(chunk)
        return destino

    def carregar_dados_clinicos(
        self,
        lotacoes_disponiveis: list[dict],
        modo: str = "auto",
        baixar_fontes: bool = False,
        limite_pacientes: int = 25,
        limite_exames: int = 300,
    ) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
        """Retorna (pacientes, atendimentos, exames, rejeicoes) prontos para ingerir_lote_mimic_staging."""
        if not lotacoes_disponiveis:
            return [], [], [], [
                {
                    "registro_bruto": "{}",
                    "motivo_rejeicao": "Sem lotações CNES disponíveis para vincular atendimentos (Regra R1/R3).",
                }
            ]

        modo_norm = (modo or "auto").strip().lower()
        if modo_norm != "demo":
            if baixar_fontes and _localizar_arquivo(self._mimic_dir, "patients") is None:
                try:
                    self.baixar_demo_physionet()
                except requests.RequestException as exc:
                    logger.warning(
                        "Falha ao baixar MIMIC-IV Demo do PhysioNet (%s); usando coorte demo.",
                        exc,
                    )

            arq_pac = _localizar_arquivo(self._mimic_dir, "patients")
            arq_adm = _localizar_arquivo(self._mimic_dir, "admissions")
            arq_lab = _localizar_arquivo(self._mimic_dir, "labevents")
            arq_dict = _localizar_arquivo(self._mimic_dir, "d_labitems")

            if arq_pac and arq_adm and arq_lab:
                return self._ler_arquivos_mimic(
                    arq_pac=arq_pac,
                    arq_adm=arq_adm,
                    arq_lab=arq_lab,
                    arq_dict=arq_dict,
                    lotacoes=lotacoes_disponiveis,
                    limite_pacientes=limite_pacientes,
                    limite_exames=limite_exames,
                )

            if modo_norm == "local":
                raise FileNotFoundError(
                    f"Arquivos MIMIC-IV (patients/admissions/labevents) não encontrados em '{self._mimic_dir}'."
                )

        return _construir_coorte_demo(lotacoes_disponiveis)

    def _ler_arquivos_mimic(
        self,
        arq_pac: Path,
        arq_adm: Path,
        arq_lab: Path,
        arq_dict: Optional[Path],
        lotacoes: list[dict],
        limite_pacientes: int,
        limite_exames: int,
    ) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
        catalogo: dict[int, str] = {k: v[0] for k, v in _CATALOGO_BASE.items()}
        if arq_dict is not None:
            with _abrir_csv(arq_dict) as fh:
                for row in csv.DictReader(fh):
                    try:
                        iid = int(row.get("itemid") or 0)
                        label = str(row.get("label") or "").strip()
                        if iid > 0 and label:
                            catalogo[iid] = label[:150]
                    except ValueError:
                        continue

        pacientes_brutos: list[dict] = []
        subjects_escolhidos: set[int] = set()
        with _abrir_csv(arq_pac) as fh:
            for idx, row in enumerate(csv.DictReader(fh)):
                if len(pacientes_brutos) >= limite_pacientes:
                    break
                sid_raw = (row.get("subject_id") or "").strip()
                idade_raw = (row.get("anchor_age") or row.get("idade") or "").strip()
                genero_raw = (row.get("gender") or row.get("genero") or "").strip()
                alergias_raw = (
                    row.get("alergias_brutas")
                    or _ALERGIAS_DEMO_POR_MOD[idx % len(_ALERGIAS_DEMO_POR_MOD)]
                )
                pacientes_brutos.append(
                    {
                        "subject_id": sid_raw,
                        "idade": idade_raw,
                        "genero": genero_raw,
                        "alergias_brutas": alergias_raw,
                    }
                )
                try:
                    subjects_escolhidos.add(int(sid_raw))
                except ValueError:
                    pass

        atendimentos_brutos: list[dict] = []
        hadms_escolhidos: set[int] = set()
        with _abrir_csv(arq_adm) as fh:
            for idx, row in enumerate(csv.DictReader(fh)):
                try:
                    sid = int((row.get("subject_id") or "").strip())
                except ValueError:
                    continue
                if sid not in subjects_escolhidos:
                    continue
                lot = lotacoes[idx % len(lotacoes)]
                motivo = (
                    row.get("admission_type")
                    or row.get("admission_location")
                    or "ADMISSAO HOSPITALAR"
                ).strip()
                if len(motivo) < 5:
                    motivo = f"ADMISSAO {motivo}"
                atendimentos_brutos.append(
                    {
                        "hadm_id": (row.get("hadm_id") or "").strip(),
                        "subject_id": sid,
                        "crm": lot["crm"],
                        "co_cnes": lot["co_cnes"],
                        "admittime": (row.get("admittime") or "").strip(),
                        "dischtime": (row.get("dischtime") or "").strip() or None,
                        "motivo_admissao": motivo,
                    }
                )
                try:
                    hadms_escolhidos.add(int((row.get("hadm_id") or "").strip()))
                except ValueError:
                    pass

        exames_prioritarios: list[dict] = []
        exames_secundarios: list[dict] = []
        itemids_sofa = set(_CATALOGO_BASE.keys())

        with _abrir_csv(arq_lab) as fh:
            for row in csv.DictReader(fh):
                hadm_raw = (row.get("hadm_id") or "").strip()
                if not hadm_raw:
                    continue
                try:
                    hadm_id = int(hadm_raw)
                except ValueError:
                    continue
                if hadm_id not in hadms_escolhidos:
                    continue
                try:
                    itemid = int((row.get("itemid") or "0").strip())
                except ValueError:
                    continue
                ex_item = {
                    "hadm_id": hadm_id,
                    "itemid": itemid,
                    "item_name": catalogo.get(itemid, f"Exame {itemid}"),
                    "valuenum": (row.get("valuenum") or "").strip(),
                    "valueuom": (row.get("valueuom") or "").strip(),
                    "charttime": (row.get("charttime") or "").strip(),
                }
                if itemid in itemids_sofa:
                    exames_prioritarios.append(ex_item)
                elif len(exames_secundarios) < limite_exames:
                    exames_secundarios.append(ex_item)
                if len(exames_prioritarios) >= limite_exames:
                    break

        exames_brutos = (exames_prioritarios + exames_secundarios)[:limite_exames]
        return _higienizar_lote_mimic(pacientes_brutos, atendimentos_brutos, exames_brutos)
