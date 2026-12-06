"""Motores determinísticos clínicos da camada Domain (SOFA, flags laboratoriais e discordância)."""

import re
import unicodedata
from typing import Any, Mapping, Optional

_STOPWORDS_PT = {
    "a",
    "ao",
    "aos",
    "as",
    "com",
    "da",
    "das",
    "de",
    "do",
    "dos",
    "e",
    "em",
    "na",
    "nas",
    "no",
    "nos",
    "o",
    "os",
    "ou",
    "para",
    "por",
    "sem",
    "sob",
    "sobre",
    "um",
    "uma",
}

_PESO_RISCO = {
    "BAIXO": 0.0,
    "MODERADO": 0.4,
    "ALTO": 0.75,
    "CRITICO": 1.0,
}


def avaliar_flag_anormal(itemid: int, valuenum: Optional[float]) -> bool:
    """Determina flag_anormal com base nas faixas laboratoriais críticas."""
    if valuenum is None:
        return False
    if itemid == 50912:  # Creatinina (mg/dL)
        return valuenum > 1.5
    if itemid == 50813:  # Lactato (mmol/L)
        return valuenum > 2.0
    if itemid == 51265:  # Plaquetas (K/uL)
        return valuenum < 150.0
    if itemid == 50885:  # Bilirrubina total (mg/dL)
        return valuenum > 1.2
    if itemid == 51301:  # Leucócitos (K/uL)
        return valuenum < 4.0 or valuenum > 11.0
    return False


def pontuar_creatinina_sofa(valor: float) -> int:
    if valor >= 5.0:
        return 4
    if valor >= 3.5:
        return 3
    if valor >= 2.0:
        return 2
    if valor >= 1.2:
        return 1
    return 0


def pontuar_plaquetas_sofa(valor: float) -> int:
    if valor < 20.0:
        return 4
    if valor < 50.0:
        return 3
    if valor < 100.0:
        return 2
    if valor < 150.0:
        return 1
    return 0


def pontuar_bilirrubina_sofa(valor: float) -> int:
    if valor >= 12.0:
        return 4
    if valor >= 6.0:
        return 3
    if valor >= 2.0:
        return 2
    if valor >= 1.2:
        return 1
    return 0


def pontuar_lactato_complementar(valor: float) -> int:
    """Marcador complementar de perfusão/hipóxia tecidual na ausência de PaO2/FiO2 e PAM."""
    if valor > 4.0:
        return 4
    if valor > 2.0:
        return 2
    return 0


def pontuar_leucocitos_complementar(valor: float) -> int:
    """Marcador complementar de resposta inflamatória/imunológica sistêmica."""
    if valor < 2.0 or valor > 20.0:
        return 2
    if valor < 4.0 or valor > 11.0:
        return 1
    return 0


def classificar_risco_sofa(escore_sofa: int) -> str:
    if escore_sofa >= 15:
        return "CRITICO"
    if escore_sofa >= 10:
        return "ALTO"
    if escore_sofa >= 6:
        return "MODERADO"
    return "BAIXO"


def calcular_sofa_laboratorial(exames: list[Mapping[str, Any]]) -> dict[str, Any]:
    """Calcula escore SOFA determinístico (0..24) a partir dos exames mais recentes por itemid."""
    mais_recentes: dict[int, float] = {}
    ordenados = sorted(
        exames,
        key=lambda e: (str(e.get("charttime") or ""), int(e.get("seq_exame") or 0)),
        reverse=True,
    )
    for ex in ordenados:
        itemid = int(ex["itemid"])
        if itemid in mais_recentes:
            continue
        val = ex.get("valuenum")
        if val is not None:
            mais_recentes[itemid] = float(val)

    renal = pontuar_creatinina_sofa(mais_recentes[50912]) if 50912 in mais_recentes else 0
    coagulacao = (
        pontuar_plaquetas_sofa(mais_recentes[51265]) if 51265 in mais_recentes else 0
    )
    hepatico = (
        pontuar_bilirrubina_sofa(mais_recentes[50885]) if 50885 in mais_recentes else 0
    )
    perfusao_lactato = (
        pontuar_lactato_complementar(mais_recentes[50813])
        if 50813 in mais_recentes
        else 0
    )
    inflamatorio_leucocitos = (
        pontuar_leucocitos_complementar(mais_recentes[51301])
        if 51301 in mais_recentes
        else 0
    )

    subescores = {
        "renal_creatinina": renal,
        "coagulacao_plaquetas": coagulacao,
        "hepatico_bilirrubina": hepatico,
        "complementar_lactato": perfusao_lactato,
        "complementar_leucocitos": inflamatorio_leucocitos,
    }
    total = min(24, sum(subescores.values()))
    return {
        "escore_sofa": total,
        "risco": classificar_risco_sofa(total),
        "subescores": subescores,
    }


def _tokenizar_texto_clinico(texto: str) -> set[str]:
    normalizado = unicodedata.normalize("NFKD", texto or "")
    sem_acentos = "".join(c for c in normalizado if not unicodedata.combining(c)).lower()
    tokens = set(re.findall(r"[a-z0-9]+", sem_acentos))
    return {t for t in tokens if len(t) > 2 and t not in _STOPWORDS_PT}


def calcular_indice_discordancia(
    hipotese_assistente: str,
    pareceres: list[Mapping[str, Any]],
) -> tuple[float, bool]:
    """Calcula índice determinístico de discordância (0..100%) e alerta de viés (> 60%)."""
    if not pareceres:
        return 0.0, False

    tokens_assistente = _tokenizar_texto_clinico(hipotese_assistente)
    pontuacoes: list[float] = []

    for parecer in pareceres:
        hipotese_agente = str(parecer.get("hipotese_diagnostica") or "")
        tokens_agente = _tokenizar_texto_clinico(hipotese_agente)
        uniao = tokens_assistente | tokens_agente
        if not uniao:
            divergencia_hipotese = 0.0
        else:
            intersecao = tokens_assistente & tokens_agente
            divergencia_hipotese = 1.0 - (len(intersecao) / len(uniao))

        risco = str(parecer.get("risco_detectado") or "BAIXO").strip().upper()
        peso_risco = _PESO_RISCO.get(risco, 0.5)
        pontuacao_agente = (0.60 * divergencia_hipotese) + (0.40 * peso_risco)
        pontuacoes.append(min(1.0, max(0.0, pontuacao_agente)))

    indice = round((sum(pontuacoes) / len(pontuacoes)) * 100.0, 2)
    return indice, indice > 60.0
