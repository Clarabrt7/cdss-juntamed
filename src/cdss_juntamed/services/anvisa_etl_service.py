"""Serviço ETL da ANVISA (Medicamentos) com detecção de CSV/encoding, classificação renal e staging."""

from __future__ import annotations

import csv
import io
import json
import logging
from pathlib import Path
import unicodedata
from typing import Optional

import requests

from cdss_juntamed.domain import DomainError, NumRegistroAnvisa

logger = logging.getLogger(__name__)

ANVISA_DADOS_ABERTOS_URL = "https://dados.anvisa.gov.br/dados/DADOS_ABERTOS_MEDICAMENTOS.csv"

_PRINCIPIOS_RISCO_ALTO = (
    "vancomicin",
    "gentamicin",
    "amicacin",
    "tobramicin",
    "anfotericin",
    "colistin",
    "polimixin",
    "cisplatin",
    "aciclovir",
    "metotrexat",
    "ciclosporin",
    "tacrolim",
    "tenofovir",
    "litio",
    "contraste",
    "estreptomicin",
)

_PRINCIPIOS_RISCO_MODERADO = (
    "meropenem",
    "imipenem",
    "ertapenem",
    "piperacilin",
    "tazobactam",
    "cefepim",
    "ceftazidim",
    "ciprofloxacin",
    "levofloxacin",
    "ibuprofen",
    "diclofenac",
    "cetoprofen",
    "naproxen",
    "meloxicam",
    "nimesulid",
    "furosemid",
    "enalapril",
    "losartan",
    "captopril",
    "espironolacton",
    "metformin",
    "enoxaparin",
    "sulfametoxazol",
    "trimetoprim",
)

# Catálogo hospitalar real baseado em registros ANVISA (inclui fármacos válidos, inativos e cancelados
# para demonstração offline e validação completa da Regra R8 / Spec 3).
_AMOSTRA_ANVISA_HOSPITALAR: list[dict] = [
    {
        "num_registro": "1023508920011",
        "nome_produto": "CLORIDRATO DE VANCOMICINA 500MG PO LIOF INJ",
        "principio_ativo": "CLORIDRATO DE VANCOMICINA",
        "situacao_registro": "VALIDO",
    },
    {
        "num_registro": "1023508920029",
        "nome_produto": "MEROPENEM TRI-HIDRATADO 1G PO SOL INJ",
        "principio_ativo": "MEROPENEM",
        "situacao_registro": "VALIDO",
    },
    {
        "num_registro": "1004310150032",
        "nome_produto": "SULFATO DE GENTAMICINA 80MG/2ML SOL INJ",
        "principio_ativo": "SULFATO DE GENTAMICINA",
        "situacao_registro": "VALIDO",
    },
    {
        "num_registro": "1004311880018",
        "nome_produto": "SULFATO DE AMICACINA 500MG/2ML SOL INJ",
        "principio_ativo": "SULFATO DE AMICACINA",
        "situacao_registro": "VALIDO",
    },
    {
        "num_registro": "1029803710014",
        "nome_produto": "PIPERACILINA SODICA + TAZOBACTAM SODICO 4G + 0,5G",
        "principio_ativo": "PIPERACILINA + TAZOBACTAM",
        "situacao_registro": "VALIDO",
    },
    {
        "num_registro": "1029802180025",
        "nome_produto": "ANFOTERICINA B DESOXICOLATO 50MG PO LIOF INJ",
        "principio_ativo": "ANFOTERICINA B",
        "situacao_registro": "VALIDO",
    },
    {
        "num_registro": "1163700550016",
        "nome_produto": "CLORIDRATO DE CEFEPIMA 2G PO SOL INJ",
        "principio_ativo": "CEFEPIMA",
        "situacao_registro": "VALIDO",
    },
    {
        "num_registro": "1058304120019",
        "nome_produto": "DIPIRONA MONOIDRATADA 500MG/ML SOL INJ",
        "principio_ativo": "DIPIRONA SODICA",
        "situacao_registro": "VALIDO",
    },
    {
        "num_registro": "1058305190024",
        "nome_produto": "OMEPRAZOL SODICO 40MG PO LIOF INJ",
        "principio_ativo": "OMEPRAZOL",
        "situacao_registro": "VALIDO",
    },
    {
        "num_registro": "1004309120041",
        "nome_produto": "FUROSEMIDA 20MG/2ML SOL INJ",
        "principio_ativo": "FUROSEMIDA",
        "situacao_registro": "VALIDO",
    },
    {
        "num_registro": "1023504110053",
        "nome_produto": "IBUPROFENO 600MG COMPRIMIDO REVESTIDO",
        "principio_ativo": "IBUPROFENO",
        "situacao_registro": "VALIDO",
    },
    {
        "num_registro": "1049712880017",
        "nome_produto": "HEMITARTARATO DE NOREPINEFRINA 2MG/ML SOL INJ",
        "principio_ativo": "NOREPINEFRINA",
        "situacao_registro": "VALIDO",
    },
    {
        "num_registro": "1004307770090",
        "nome_produto": "CLORIDRATO DE CIPROFLOXACINO 200MG/100ML BOLSA IV",
        "principio_ativo": "CIPROFLOXACINO",
        "situacao_registro": "INATIVO",
    },
    {
        "num_registro": "1023501190088",
        "nome_produto": "DICLOFENACO SODICO 75MG/3ML SOL INJ (DESCONTINUADO)",
        "principio_ativo": "DICLOFENACO SODICO",
        "situacao_registro": "CANCELADO",
    },
    # Registro propositalmente malformado para exercitar etl_audit_log sem abortar lote
    {
        "num_registro": "INVALIDO",
        "nome_produto": "REGISTRO CORROMPIDO ANVISA (TESTE AUDITORIA)",
        "principio_ativo": "",
        "situacao_registro": "VALIDO",
    },
]


def _normalizar_texto(texto: str) -> str:
    norm = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in norm if not unicodedata.combining(c)).lower().strip()


def classificar_risco_renal(nome_produto: str, principio_ativo: str = "", classe: str = "") -> str:
    """Deriva categoria_risco_renal determinística a partir do princípio ativo/classe terapêutica."""
    corpus = _normalizar_texto(f"{nome_produto} {principio_ativo} {classe}")
    if any(termo in corpus for termo in _PRINCIPIOS_RISCO_ALTO):
        return "ALTO"
    if any(termo in corpus for termo in _PRINCIPIOS_RISCO_MODERADO):
        return "MODERADO"
    return "BAIXO"


def normalizar_situacao_registro(valor: str) -> str:
    texto = _normalizar_texto(valor)
    if any(t in texto for t in ("valid", "ativ", "vigente")):
        return "VALIDO"
    if any(t in texto for t in ("cancel", "caduc", "cassad", "indefer")):
        return "CANCELADO"
    return "INATIVO"


def _decodificar_bytes_csv(conteudo: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "latin-1", "iso-8859-1"):
        try:
            return conteudo.decode(encoding)
        except UnicodeDecodeError:
            continue
    return conteudo.decode("latin-1", errors="replace")


def _detectar_delimitador(amostra: str) -> str:
    primeira_linha = amostra.splitlines()[0] if amostra.splitlines() else amostra
    if primeira_linha.count(";") >= primeira_linha.count(",") and ";" in primeira_linha:
        return ";"
    try:
        dialect = csv.Sniffer().sniff(amostra[:4096], delimiters=";,|\t")
        return dialect.delimiter
    except csv.Error:
        return ","


def _normalizar_cabecalho(chave: str) -> str:
    return _normalizar_texto(chave).replace(" ", "_").replace("-", "_")


class AnvisaEtlService:
    """Lê, higieniza e normaliza o catálogo público de medicamentos da ANVISA."""

    def __init__(
        self,
        csv_path: str | Path = "data/raw/anvisa_medicamentos.csv",
        download_url: str = ANVISA_DADOS_ABERTOS_URL,
        timeout: int = 45,
    ) -> None:
        self._csv_path = Path(csv_path)
        self._download_url = download_url
        self._timeout = timeout

    def baixar_csv_oficial(self) -> Path:
        """Baixa o CSV aberto da ANVISA para data/raw/."""
        self._csv_path.parent.mkdir(parents=True, exist_ok=True)
        resp = requests.get(self._download_url, timeout=self._timeout, stream=True)
        resp.raise_for_status()
        with self._csv_path.open("wb") as fh:
            for chunk in resp.iter_content(chunk_size=65536):
                if chunk:
                    fh.write(chunk)
        return self._csv_path

    def carregar_medicamentos(
        self,
        modo: str = "auto",
        baixar_fontes: bool = False,
        limite: int = 250,
    ) -> tuple[list[dict], list[dict]]:
        """Retorna (medicamentos_validos, rejeicoes) prontos para ingerir_lote_anvisa_staging."""
        modo_norm = (modo or "auto").strip().lower()

        if modo_norm != "demo":
            if baixar_fontes and not self._csv_path.exists():
                try:
                    self.baixar_csv_oficial()
                except requests.RequestException as exc:
                    logger.warning(
                        "Não foi possível baixar CSV ANVISA (%s); usando amostra hospitalar.",
                        exc,
                    )

            if self._csv_path.exists() and self._csv_path.stat().st_size > 0:
                return self._processar_csv(self._csv_path, limite=limite)

            if modo_norm == "local":
                raise FileNotFoundError(
                    f"Arquivo CSV da ANVISA não encontrado em '{self._csv_path}'."
                )

        return self._processar_registros_brutos(_AMOSTRA_ANVISA_HOSPITALAR, limite=limite)

    def _processar_csv(self, caminho: Path, limite: int) -> tuple[list[dict], list[dict]]:
        texto = _decodificar_bytes_csv(caminho.read_bytes())
        delimitador = _detectar_delimitador(texto[:8192])
        reader = csv.DictReader(io.StringIO(texto), delimiter=delimitador)

        brutos: list[dict] = []
        prioritarios: list[dict] = []
        regulares: list[dict] = []

        for row in reader:
            norm = {_normalizar_cabecalho(k or ""): (v or "").strip() for k, v in row.items()}
            registro = (
                norm.get("numero_registro_produto")
                or norm.get("num_registro")
                or norm.get("registro")
                or ""
            )
            nome = (
                norm.get("nome_produto")
                or norm.get("produto")
                or norm.get("medicamento")
                or ""
            )
            principio = (
                norm.get("principio_ativo")
                or norm.get("substancia")
                or ""
            )
            classe = (
                norm.get("classe_terapeutica")
                or norm.get("categoria_regulatoria")
                or ""
            )
            situacao = (
                norm.get("situacao_registro")
                or norm.get("situacao")
                or "VALIDO"
            )
            item = {
                "num_registro": registro,
                "nome_produto": nome,
                "principio_ativo": principio,
                "classe_terapeutica": classe,
                "situacao_registro": situacao,
            }
            risco = classificar_risco_renal(nome, principio, classe)
            if risco in ("ALTO", "MODERADO") or normalizar_situacao_registro(situacao) != "VALIDO":
                prioritarios.append(item)
            else:
                regulares.append(item)

            if len(prioritarios) >= limite and len(regulares) >= limite:
                break

        brutos = (prioritarios[: int(limite * 0.6)] + regulares)[:limite]
        return self._processar_registros_brutos(brutos, limite=limite)

    def _processar_registros_brutos(
        self, registros: list[dict], limite: int
    ) -> tuple[list[dict], list[dict]]:
        validos_por_reg: dict[str, dict] = {}
        rejeicoes: list[dict] = []

        for item in registros:
            reg_bruto = str(item.get("num_registro") or "").strip().replace(".", "").replace("-", "").replace(" ", "")
            nome_bruto = str(item.get("nome_produto") or "").strip()
            principio = str(item.get("principio_ativo") or "").strip()
            classe = str(item.get("classe_terapeutica") or "").strip()
            sit_bruta = str(item.get("situacao_registro") or "VALIDO").strip()

            if not reg_bruto or not nome_bruto:
                rejeicoes.append(
                    {
                        "registro_bruto": json.dumps(item, ensure_ascii=False, default=str),
                        "motivo_rejeicao": "Registro ANVISA rejeitado: num_registro ou nome_produto ausente.",
                    }
                )
                continue

            try:
                reg_vo = NumRegistroAnvisa(reg_bruto)
            except DomainError as exc:
                rejeicoes.append(
                    {
                        "registro_bruto": json.dumps(item, ensure_ascii=False, default=str),
                        "motivo_rejeicao": f"Registro ANVISA inválido: {exc}",
                    }
                )
                continue

            risco = classificar_risco_renal(nome_bruto, principio, classe)
            situacao = normalizar_situacao_registro(sit_bruta)

            validos_por_reg[reg_vo.valor] = {
                "num_registro": reg_vo.valor,
                "nome_produto": nome_bruto[:200],
                "categoria_risco_renal": risco,
                "situacao_registro": situacao,
            }
            if len(validos_por_reg) >= limite:
                break

        return list(validos_por_reg.values()), rejeicoes
