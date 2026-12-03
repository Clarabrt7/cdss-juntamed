"""Serviço base de consumo web OpenDataSUS/CNES (sem download de arquivos)."""

import requests


class CnesWebService:
    def __init__(self, api_url: str, codigo_uf: str, codigo_municipio: str, limit: int = 10) -> None:
        self._api_url = api_url
        self._codigo_uf = codigo_uf
        self._codigo_municipio = codigo_municipio
        self._limit = limit

    def buscar_unidades_cnes(self) -> list[dict]:
        resp = requests.get(
            self._api_url,
            params={
                "codigo_uf": self._codigo_uf,
                "codigo_municipio": self._codigo_municipio,
                "limit": self._limit,
                "offset": 0,
            },
            timeout=15,
        )
        resp.raise_for_status()
        brutos = resp.json().get("estabelecimentos", [])
        return [
            {
                "co_cnes": item.get("codigo_cnes"),
                "no_fantasia": item.get("nome_fantasia"),
                "nome_razao_social": item.get("nome_razao_social"),
                "codigo_municipio": item.get("codigo_municipio"),
            }
            for item in brutos
        ]
