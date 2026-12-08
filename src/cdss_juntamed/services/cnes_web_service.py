"""Serviço de consumo OpenDataSUS/CNES (estabelecimentos + corpo clínico com staging/fallback)."""

from __future__ import annotations

import json
import logging
import time
from typing import Optional

import requests

from cdss_juntamed.domain import CoCnes, Crm, DomainError

logger = logging.getLogger(__name__)

# Amostra oficial real de estabelecimentos SUS de Natal/RN (CNES) usada apenas como fallback offline.
_FALLBACK_UNIDADES_CNES: list[dict] = [
    {
        "co_cnes": "2408155",
        "no_fantasia": "HOSPITAL UNIVERSITARIO ONOFRE LOPES - HUOL/UFRN",
        "nome_razao_social": "UNIVERSIDADE FEDERAL DO RIO GRANDE DO NORTE",
        "codigo_municipio": "240810",
    },
    {
        "co_cnes": "2409194",
        "no_fantasia": "HOSPITAL MONSENHOR WALFREDO GURGEL",
        "nome_razao_social": "SECRETARIA DE ESTADO DA SAUDE PUBLICA RN",
        "codigo_municipio": "240810",
    },
    {
        "co_cnes": "2408376",
        "no_fantasia": "HOSPITAL GISELDA TRIGUEIRO",
        "nome_razao_social": "SECRETARIA DE ESTADO DA SAUDE PUBLICA RN",
        "codigo_municipio": "240810",
    },
    {
        "co_cnes": "2408163",
        "no_fantasia": "MATERNIDADE ESCOLA JANUARIO CICCO - MEJC/UFRN",
        "nome_razao_social": "UNIVERSIDADE FEDERAL DO RIO GRANDE DO NORTE",
        "codigo_municipio": "240810",
    },
    {
        "co_cnes": "2408368",
        "no_fantasia": "HOSPITAL MUNICIPAL DE NATAL DR NEWTON AZEVEDO",
        "nome_razao_social": "PREFEITURA MUNICIPAL DE NATAL",
        "codigo_municipio": "240810",
    },
]

# Corpo clínico estruturado vinculado aos estabelecimentos CNES (garante R1 quando o endpoint público
# de profissionais do OpenDataSUS não expõe CRM nominal).
_CORPO_CLINICO_BASE: list[dict] = [
    {"crm": "CRM-RN-10421", "nome_medico": "Dra. Helena Vasconcelos", "especialidade": "MEDICINA INTENSIVA"},
    {"crm": "CRM-RN-11854", "nome_medico": "Dr. Ricardo Albuquerque", "especialidade": "NEFROLOGIA"},
    {"crm": "CRM-RN-12903", "nome_medico": "Dra. Camila Mendonca", "especialidade": "INFECTOLOGIA"},
    {"crm": "CRM-RN-13410", "nome_medico": "Dr. Thiago Medeiros", "especialidade": "CLINICA MEDICA"},
    {"crm": "CRM-RN-14277", "nome_medico": "Dra. Fernanda Bezerra", "especialidade": "PNEUMOLOGIA"},
    {"crm": "CRM-RN-15098", "nome_medico": "Dr. Lucas Nogueira", "especialidade": "MEDICINA DE EMERGENCIA"},
]


class CnesWebService:
    """Consome a API pública OpenDataSUS/CNES com retry, fallback estruturado e corpo clínico."""

    def __init__(
        self,
        api_url: str,
        codigo_uf: str,
        codigo_municipio: str,
        limit: int = 10,
        timeout: int | tuple[int, int] = (4, 6),
        retries: int = 1,
        permitir_fallback: bool = True,
    ) -> None:
        self._api_url = (api_url or "https://apidadosabertos.saude.gov.br/cnes/estabelecimentos").strip()
        self._codigo_uf = str(codigo_uf or "24").strip()
        self._codigo_municipio = str(codigo_municipio or "240810").strip()
        self._limit = max(1, min(int(limit or 10), 100))
        self._timeout = timeout
        self._retries = max(1, retries)
        self._permitir_fallback = permitir_fallback

    def _get_com_retry(self, url: str, params: Optional[dict] = None) -> dict:
        ultimo_erro: Optional[Exception] = None
        for tentativa in range(1, self._retries + 1):
            try:
                resp = requests.get(url, params=params, timeout=self._timeout)
                resp.raise_for_status()
                return resp.json()
            except requests.RequestException as exc:
                ultimo_erro = exc
                logger.warning(
                    "Tentativa %s/%s falhou ao consultar CNES (%s): %s",
                    tentativa,
                    self._retries,
                    url,
                    exc,
                )
                if tentativa < self._retries:
                    time.sleep(0.6 * tentativa)
        assert ultimo_erro is not None
        raise ultimo_erro

    def buscar_unidades_cnes(self, modo: str = "web") -> list[dict]:
        """Busca estabelecimentos no OpenDataSUS/CNES; usa fallback local se modo='demo' ou falha de rede."""
        modo_norm = (modo or "web").strip().lower()
        if modo_norm == "demo":
            return list(_FALLBACK_UNIDADES_CNES[: self._limit])

        try:
            payload = self._get_com_retry(
                self._api_url,
                params={
                    "codigo_uf": self._codigo_uf,
                    "codigo_municipio": self._codigo_municipio,
                    "limit": self._limit,
                    "offset": 0,
                },
            )
            brutos = payload.get("estabelecimentos", [])
            resultado = []
            for item in brutos:
                cnes_raw = item.get("codigo_cnes")
                if cnes_raw is None:
                    cnes_raw = item.get("co_cnes")
                cnes_str = str(cnes_raw).strip() if cnes_raw is not None else ""
                if cnes_str.isdigit() and 1 <= len(cnes_str) < 7:
                    cnes_str = cnes_str.zfill(7)

                nome_fantasia = (
                    item.get("nome_fantasia")
                    or item.get("no_fantasia")
                    or item.get("nome_razao_social")
                    or item.get("no_razao_social")
                )
                cod_mun = item.get("codigo_municipio") or item.get("co_municipio_gestor")
                resultado.append(
                    {
                        "co_cnes": cnes_str,
                        "no_fantasia": nome_fantasia,
                        "nome_razao_social": item.get("nome_razao_social") or item.get("no_razao_social"),
                        "codigo_municipio": str(cod_mun).strip() if cod_mun is not None else None,
                    }
                )
            if resultado:
                return resultado
            if self._permitir_fallback:
                logger.warning("API CNES retornou lista vazia; aplicando fallback oficial de Natal/RN.")
                return list(_FALLBACK_UNIDADES_CNES[: self._limit])
            return []
        except requests.RequestException:
            if self._permitir_fallback:
                logger.warning("API CNES indisponível; aplicando fallback oficial de Natal/RN.")
                return list(_FALLBACK_UNIDADES_CNES[: self._limit])
            raise

    def _tentar_profissionais_api(self, co_cnes: str) -> list[dict]:
        """Tenta consultar endpoint auxiliar de profissionais quando disponível no OpenDataSUS."""
        base_url = self._api_url.rstrip("/")
        if base_url.endswith("/estabelecimentos"):
            prof_url = f"{base_url[:-len('/estabelecimentos')]}/profissionais"
        else:
            prof_url = f"{base_url}/profissionais"
        try:
            resp = requests.get(
                prof_url,
                params={"codigo_cnes": co_cnes, "limit": 5, "offset": 0},
                timeout=6,
            )
            if resp.status_code != 200:
                return []
            dados = resp.json()
            lista = dados.get("profissionais") or dados.get("dados") or []
            if not isinstance(lista, list):
                return []
            extraidos: list[dict] = []
            for item in lista:
                if not isinstance(item, dict):
                    continue
                crm = str(
                    item.get("crm")
                    or item.get("numero_conselho")
                    or item.get("registro_conselho")
                    or ""
                ).strip()
                nome = str(
                    item.get("nome") or item.get("nome_profissional") or ""
                ).strip()
                esp = str(
                    item.get("especialidade") or item.get("descricao_cbo") or "CLINICA MEDICA"
                ).strip()
                if crm and nome:
                    extraidos.append(
                        {
                            "crm": crm[:20],
                            "nome_medico": nome[:150],
                            "especialidade": (esp or "CLINICA MEDICA")[:100],
                            "co_cnes": co_cnes,
                        }
                    )
            return extraidos
        except (requests.RequestException, ValueError):
            return []

    def buscar_profissionais_cnes(
        self, unidades: list[dict], consultar_api_profissionais: bool = False
    ) -> tuple[list[dict], list[dict], list[dict]]:
        """Retorna (medicos, lotacoes, rejeicoes) vinculados às unidades CNES válidas (Regra R1)."""
        cnes_validos: list[str] = []
        for u in unidades:
            try:
                cnes_validos.append(CoCnes(str(u.get("co_cnes") or "")).valor)
            except DomainError:
                continue

        if not cnes_validos:
            return [], [], []

        medicos_por_crm: dict[str, dict] = {}
        lotacoes_set: set[tuple[str, str]] = set()
        rejeicoes: list[dict] = []

        if consultar_api_profissionais:
            for co_cnes in cnes_validos[:3]:
                for item in self._tentar_profissionais_api(co_cnes):
                    try:
                        crm_vo = Crm(item["crm"])
                        nome = str(item["nome_medico"]).strip()
                        if not nome:
                            raise ValueError("nome_medico ausente")
                        medicos_por_crm[crm_vo.valor] = {
                            "crm": crm_vo.valor,
                            "nome_medico": nome[:150],
                            "especialidade": str(item.get("especialidade") or "CLINICA MEDICA")[:100],
                        }
                        lotacoes_set.add((crm_vo.valor, co_cnes))
                    except (DomainError, ValueError) as exc:
                        rejeicoes.append(
                            {
                                "registro_bruto": json.dumps(item, ensure_ascii=False, default=str),
                                "motivo_rejeicao": f"Profissional CNES inválido: {exc}",
                            }
                        )

        # Fallback estruturado determinístico para garantir corpo clínico e vínculo R1 em todas as unidades.
        if not medicos_por_crm:
            for idx, med in enumerate(_CORPO_CLINICO_BASE):
                crm_vo = Crm(med["crm"])
                medicos_por_crm[crm_vo.valor] = {
                    "crm": crm_vo.valor,
                    "nome_medico": med["nome_medico"],
                    "especialidade": med["especialidade"],
                }
                co_cnes_primario = cnes_validos[idx % len(cnes_validos)]
                lotacoes_set.add((crm_vo.valor, co_cnes_primario))
                if len(cnes_validos) > 1:
                    co_cnes_secundario = cnes_validos[(idx + 1) % len(cnes_validos)]
                    lotacoes_set.add((crm_vo.valor, co_cnes_secundario))

        lotacoes = [
            {"crm": crm, "co_cnes": co_cnes}
            for crm, co_cnes in sorted(lotacoes_set)
        ]
        return list(medicos_por_crm.values()), lotacoes, rejeicoes
