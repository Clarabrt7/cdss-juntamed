"""Serviço de Junta Médica Multiagente com Groq LLM + Fallback Determinístico Clínico."""

from __future__ import annotations

import json
import logging
import unicodedata
from typing import Any, Optional

import requests

from cdss_juntamed.domain import RiscoDetectado, calcular_sofa_laboratorial

logger = logging.getLogger(__name__)

_RISCOS_VALIDOS = {r.value for r in RiscoDetectado}


def _normalizar_ascii(texto: str) -> str:
    norm = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in norm if not unicodedata.combining(c)).lower()


def _extrair_ultimos_marcadores(exames: list[dict]) -> dict[int, float]:
    ordenados = sorted(
        exames,
        key=lambda e: (str(e.get("charttime") or ""), int(e.get("seq_exame") or 0)),
        reverse=True,
    )
    marcadores: dict[int, float] = {}
    for ex in ordenados:
        try:
            itemid = int(ex.get("itemid") or 0)
        except (TypeError, ValueError):
            continue
        if itemid <= 0 or itemid in marcadores:
            continue
        val = ex.get("valuenum")
        if val is not None:
            try:
                marcadores[itemid] = float(val)
            except (TypeError, ValueError):
                continue
    return marcadores


def _selecionar_diretriz(
    diretrizes: list[dict], palavras_chave: tuple[str, ...], fallback_idx: int = 0
) -> int:
    for d in diretrizes:
        titulo = _normalizar_ascii(str(d.get("titulo_protocolo") or ""))
        if any(p in titulo for p in palavras_chave):
            return int(d["id_diretriz"])
    if diretrizes:
        return int(diretrizes[fallback_idx % len(diretrizes)]["id_diretriz"])
    return 1


class GroqModeloIAService:
    """Implementa ModeloIAPort usando Groq Chat Completions com fallback determinístico offline."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "llama-3.1-8b-instant",
        api_url: str = "https://api.groq.com/openai/v1/chat/completions",
        timeout: int = 25,
    ) -> None:
        self._api_key = (api_key or "").strip()
        self._model = (model or "llama-3.1-8b-instant").strip()
        self._api_url = (api_url or "https://api.groq.com/openai/v1/chat/completions").strip()
        self._timeout = timeout

    def gerar_parecer(
        self,
        hadm_id: int,
        hipotese: str,
        exames: list[dict],
        alergias: Optional[list[str]] = None,
        agentes: Optional[list[dict]] = None,
        diretrizes: Optional[list[dict]] = None,
    ) -> dict:
        agentes_lista = list(agentes or [])
        diretrizes_lista = list(diretrizes or [])
        alergias_lista = [str(a).strip() for a in (alergias or []) if str(a).strip()]

        if self._api_key:
            try:
                pareceres_llm = self._chamar_groq(
                    hadm_id=hadm_id,
                    hipotese=hipotese,
                    exames=exames,
                    alergias=alergias_lista,
                    agentes=agentes_lista,
                    diretrizes=diretrizes_lista,
                )
                if len(pareceres_llm) >= 2:
                    return {
                        "modo_ia": "groq_llm",
                        "pareceres": pareceres_llm,
                    }
                logger.warning(
                    "Resposta Groq retornou menos de 2 pareceres válidos; acionando fallback determinístico."
                )
            except Exception as exc:
                logger.warning(
                    "Falha ao consultar API Groq (%s); acionando fallback determinístico.",
                    exc,
                )

        pareceres_fb = self._gerar_fallback_deterministico(
            hadm_id=hadm_id,
            hipotese=hipotese,
            exames=exames,
            alergias=alergias_lista,
            agentes=agentes_lista,
            diretrizes=diretrizes_lista,
        )
        return {
            "modo_ia": "fallback_deterministico",
            "pareceres": pareceres_fb,
        }

    def _chamar_groq(
        self,
        hadm_id: int,
        hipotese: str,
        exames: list[dict],
        alergias: list[str],
        agentes: list[dict],
        diretrizes: list[dict],
    ) -> list[dict]:
        exames_compactos = [
            {
                "itemid": ex.get("itemid"),
                "item_name": ex.get("item_name"),
                "valuenum": ex.get("valuenum"),
                "valueuom": ex.get("valueuom"),
                "flag_anormal": bool(ex.get("flag_anormal", False)),
                "charttime": str(ex.get("charttime") or ""),
            }
            for ex in exames[:15]
        ]
        agentes_compactos = [
            {
                "id_agente": int(a["id_agente"]),
                "nome_agente": a.get("nome_agente"),
                "tipo_agente": a.get("tipo_agente"),
            }
            for a in agentes
        ]
        diretrizes_compactas = [
            {
                "id_diretriz": int(d["id_diretriz"]),
                "titulo_protocolo": d.get("titulo_protocolo"),
            }
            for d in diretrizes
        ]

        sofa_info = calcular_sofa_laboratorial(exames)

        system_prompt = (
            "Você é a Junta Médica Multiagente do CDSS-JuntaMed (UTI / SUS / CONITEC). "
            "Responda ESTRITAMENTE em JSON válido no formato:\n"
            '{"pareceres": [{"id_agente": int, "hipotese_diagnostica": str, '
            '"risco_detectado": "BAIXO"|"MODERADO"|"ALTO"|"CRITICO", '
            '"texto_parecer": str, "diretrizes_ids": [int]}]}\n'
            "Regras obrigatórias:\n"
            "1) Gere exatamente 1 parecer para cada id_agente fornecido.\n"
            "2) O agente Red-Team Clínico deve atuar como advogado do diabo contra viés de ancoragem.\n"
            "3) Use EXCLUSIVAMENTE id_agente e id_diretriz existentes nas listas fornecidas (Regra R6 e R7).\n"
            "4) Cada parecer deve citar ao menos 1 id_diretriz válido em diretrizes_ids.\n"
            "5) Seja clínico, objetivo e fundamentado nos marcadores laboratoriais e alergias."
        )

        user_payload = {
            "hadm_id": hadm_id,
            "hipotese_assistente": hipotese,
            "sofa_calculado": sofa_info,
            "alergias_paciente": alergias,
            "exames_recentes": exames_compactos,
            "agentes_disponiveis": agentes_compactos,
            "diretrizes_disponiveis": diretrizes_compactas,
        }

        resp = requests.post(
            self._api_url,
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self._model,
                "response_format": {"type": "json_object"},
                "temperature": 0.2,
                "max_tokens": 1100,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": json.dumps(user_payload, ensure_ascii=False),
                    },
                ],
            },
            timeout=self._timeout,
        )
        resp.raise_for_status()
        body = resp.json()
        content = body["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        brutos = parsed.get("pareceres") if isinstance(parsed, dict) else None
        if not isinstance(brutos, list):
            return []

        return self._sanitizar_pareceres_llm(brutos, agentes_compactos, diretrizes_compactas)

    def _sanitizar_pareceres_llm(
        self,
        brutos: list[Any],
        agentes: list[dict],
        diretrizes: list[dict],
    ) -> list[dict]:
        agentes_validos = {int(a["id_agente"]) for a in agentes}
        diretrizes_validas = {int(d["id_diretriz"]) for d in diretrizes}
        diretriz_fallback = int(diretrizes[0]["id_diretriz"]) if diretrizes else 1

        vistos: set[int] = set()
        sanitizados: list[dict] = []
        for item in brutos:
            if not isinstance(item, dict):
                continue
            try:
                id_agente = int(item.get("id_agente") or 0)
            except (TypeError, ValueError):
                continue
            if id_agente not in agentes_validos or id_agente in vistos:
                continue

            hipotese_ag = str(item.get("hipotese_diagnostica") or "").strip()[:200]
            texto = str(item.get("texto_parecer") or "").strip()
            if not hipotese_ag or not texto:
                continue

            risco = str(item.get("risco_detectado") or "MODERADO").strip().upper()
            if risco not in _RISCOS_VALIDOS:
                risco = "MODERADO"

            dirs_raw = item.get("diretrizes_ids") or []
            dirs_ok: list[int] = []
            if isinstance(dirs_raw, list):
                for d in dirs_raw:
                    try:
                        d_int = int(d)
                    except (TypeError, ValueError):
                        continue
                    if d_int in diretrizes_validas and d_int not in dirs_ok:
                        dirs_ok.append(d_int)
            if not dirs_ok:
                dirs_ok = [diretriz_fallback]

            vistos.add(id_agente)
            sanitizados.append(
                {
                    "id_agente": id_agente,
                    "hipotese_diagnostica": hipotese_ag,
                    "risco_detectado": risco,
                    "texto_parecer": texto,
                    "diretrizes_ids": dirs_ok,
                }
            )
        return sanitizados

    def _gerar_fallback_deterministico(
        self,
        hadm_id: int,
        hipotese: str,
        exames: list[dict],
        alergias: list[str],
        agentes: list[dict],
        diretrizes: list[dict],
    ) -> list[dict]:
        marcadores = _extrair_ultimos_marcadores(exames)
        sofa = calcular_sofa_laboratorial(exames)
        escore_sofa: int = int(sofa["escore_sofa"])
        risco_sofa: str = str(sofa["risco"])

        creatinina = marcadores.get(50912)
        lactato = marcadores.get(50813)
        plaquetas = marcadores.get(51265)
        bilirrubina = marcadores.get(50885)
        leucocitos = marcadores.get(51301)
        qtd_anormais = sum(1 for ex in exames if bool(ex.get("flag_anormal")))

        dir_sepse = _selecionar_diretriz(diretrizes, ("sepse", "choque"), 0)
        dir_renal = _selecionar_diretriz(diretrizes, ("renal", "injuria", "antimicrobian"), 1)
        dir_sofa = _selecionar_diretriz(diretrizes, ("sofa", "terapia intensiva"), 2)
        dir_presc = _selecionar_diretriz(diretrizes, ("prescricao", "medicamento", "anvisa"), 3)

        alergia_txt = (
            f"Alergias registradas: {', '.join(alergias)}."
            if alergias
            else "Nenhuma alergia cadastrada para o paciente."
        )

        tem_sinal_sepse = (
            (lactato is not None and lactato > 2.0)
            or (leucocitos is not None and (leucocitos > 11.0 or leucocitos < 4.0))
            or escore_sofa >= 6
        )
        tem_disfuncao_renal = creatinina is not None and creatinina > 1.5
        tem_coagulopatia = plaquetas is not None and plaquetas < 150.0
        tem_disfuncao_hepatica = bilirrubina is not None and bilirrubina > 1.2

        resumo_labs: list[str] = []
        if creatinina is not None:
            resumo_labs.append(f"creatinina {creatinina:.2f} mg/dL")
        if lactato is not None:
            resumo_labs.append(f"lactato {lactato:.2f} mmol/L")
        if plaquetas is not None:
            resumo_labs.append(f"plaquetas {plaquetas:.0f} K/uL")
        if bilirrubina is not None:
            resumo_labs.append(f"bilirrubina {bilirrubina:.2f} mg/dL")
        if leucocitos is not None:
            resumo_labs.append(f"leucócitos {leucocitos:.1f} K/uL")
        labs_str = ", ".join(resumo_labs) if resumo_labs else "sem marcadores críticos recentes"

        pareceres: list[dict] = []
        for idx, agente in enumerate(agentes):
            id_ag = int(agente["id_agente"])
            nome_norm = _normalizar_ascii(
                f"{agente.get('nome_agente', '')} {agente.get('tipo_agente', '')}"
            )

            if "sofa" in nome_norm or "sentinela" in nome_norm or "triagem" in nome_norm:
                if escore_sofa >= 10 or (lactato is not None and lactato > 4.0):
                    hip_ag = "Sepse Grave com Disfunção Orgânica Múltipla"
                    risco_ag = "CRITICO" if escore_sofa >= 15 else "ALTO"
                elif tem_sinal_sepse or qtd_anormais >= 2:
                    hip_ag = "Disfunção Orgânica em Evolução / Alerta de Sepse"
                    risco_ag = "ALTO" if escore_sofa >= 6 else "MODERADO"
                else:
                    hip_ag = hipotese[:200]
                    risco_ag = risco_sofa

                texto_ag = (
                    f"[Atendimento {hadm_id}] Triagem SOFA laboratorial = {escore_sofa}/24 "
                    f"(classificação {risco_sofa}; {qtd_anormais} exame(s) anormais; {labs_str}). "
                    f"{'Recomenda-se monitoramento intensivo contínuo e reavaliação horária de perfusão.' if tem_sinal_sepse else 'Quadro laboratorial estável no momento, manter vigilância de tendência.'}"
                )
                dirs_ag = list(dict.fromkeys([dir_sofa, dir_sepse] if tem_sinal_sepse else [dir_sofa]))

            elif "red-team" in nome_norm or "red team" in nome_norm or "diabo" in nome_norm or "diferencial" in nome_norm:
                if tem_sinal_sepse and tem_disfuncao_renal:
                    hip_ag = "Choque Séptico Oculto com Injúria Renal Aguda Secundária"
                    risco_ag = "CRITICO" if (lactato is not None and lactato > 4.0) else "ALTO"
                    texto_ag = (
                        f"Contraponto à hipótese inicial ('{hipotese}'): a coexistência de disfunção renal "
                        f"(creatinina {creatinina:.2f} mg/dL) e sinais sistêmicos ({labs_str}) sugere risco elevado "
                        f"de viés de ancoragem. Investigar foco infeccioso profundo, sepse com hipoperfusão tecidual "
                        f"e necessidade de escalonamento imediato. {alergia_txt}"
                    )
                    dirs_ag = list(dict.fromkeys([dir_sepse, dir_renal]))
                elif tem_sinal_sepse or tem_coagulopatia or tem_disfuncao_hepatica:
                    hip_ag = "Síndrome Inflamatória Sistêmica / Sepse de Foco Não Controlado"
                    risco_ag = "ALTO"
                    texto_ag = (
                        f"Análise Red-Team questiona a hipótese '{hipotese}' diante das alterações laboratoriais "
                        f"({labs_str}). Descartar sepse oculta, coagulopatia associada à infecção ou colestase séptica "
                        f"antes de consolidar conduta conservadora. {alergia_txt}"
                    )
                    dirs_ag = list(dict.fromkeys([dir_sepse, dir_sofa]))
                else:
                    hip_ag = "Diagnóstico Diferencial Inflamatório / Metabólico a Esclarecer"
                    risco_ag = "MODERADO"
                    texto_ag = (
                        f"Revisão contra viés de ancoragem sobre '{hipotese}': embora não haja disfunção orgânica "
                        f"franca ({labs_str}), recomenda-se manter diagnósticos diferenciais abertos e reavaliar exames "
                        f"seriados em 6 horas. {alergia_txt}"
                    )
                    dirs_ag = [dir_sofa]

            elif "farmaco" in nome_norm or "renal" in nome_norm:
                if tem_disfuncao_renal:
                    hip_ag = "Injúria Renal Aguda / Risco Nefrotóxico Elevado"
                    risco_ag = "CRITICO" if creatinina >= 3.5 else "ALTO"
                    texto_ag = (
                        f"Creatinina sérica elevada ({creatinina:.2f} mg/dL > 1.5 mg/dL). "
                        f"Risco alto de nefrotoxicidade medicamentosa: ajustar posologia de antimicrobianos "
                        f"(ex.: vancomicina, meropenem, aminoglicosídeos), evitar AINEs e monitorar débito urinário. "
                        f"{alergia_txt}"
                    )
                    dirs_ag = list(dict.fromkeys([dir_renal, dir_presc]))
                else:
                    hip_ag = "Perfil Farmacovigilância Renal Preservado"
                    risco_ag = "MODERADO" if alergias else "BAIXO"
                    texto_ag = (
                        f"Função renal sem alerta crítico no momento ({labs_str}). "
                        f"Conferir validação ativa na ANVISA (Regra R8) e histórico de hipersensibilidade antes de prescrever. "
                        f"{alergia_txt}"
                    )
                    dirs_ag = [dir_presc]

            elif "auditor" in nome_norm or "conitec" in nome_norm or "protocolo" in nome_norm:
                if tem_sinal_sepse:
                    hip_ag = "Conformidade Obrigatória com Pacote de 1h CONITEC Sepse"
                    risco_ag = "ALTO"
                    texto_ag = (
                        f"Auditoria CONITEC/SUS para atendimento {hadm_id}: marcadores ({labs_str}) ativam protocolo "
                        f"de sepse (hemoculturas, lactato seriado, antimicrobiano de amplo espectro ajustado à função renal "
                        f"e ressuscitação volêmica criteriosa). {alergia_txt}"
                    )
                    dirs_ag = list(dict.fromkeys([dir_sepse, dir_presc]))
                else:
                    hip_ag = f"Monitoramento Protocolar CONITEC ({hipotese[:120]})"
                    risco_ag = "MODERADO" if tem_disfuncao_renal else "BAIXO"
                    texto_ag = (
                        f"Auditoria de conformidade para '{hipotese}': recomenda-se documentar justificativa clínica, "
                        f"manter rastreabilidade de exames seriados ({labs_str}) e validar prescrições segundo "
                        f"protocolos oficiais CONITEC/MS. {alergia_txt}"
                    )
                    dirs_ag = list(dict.fromkeys([dir_presc, dir_sofa]))

            else:
                hip_ag = f"Avaliação Complementar — {hipotese[:150]}"
                risco_ag = risco_sofa
                texto_ag = (
                    f"Parecer complementar do agente '{agente.get('nome_agente')}' para o atendimento {hadm_id} "
                    f"com base nos dados laboratoriais ({labs_str}) e SOFA {escore_sofa}/24. {alergia_txt}"
                )
                dirs_ag = [_selecionar_diretriz(diretrizes, ("protocolo",), idx)]

            pareceres.append(
                {
                    "id_agente": id_ag,
                    "hipotese_diagnostica": hip_ag[:200],
                    "risco_detectado": risco_ag if risco_ag in _RISCOS_VALIDOS else "MODERADO",
                    "texto_parecer": texto_ag,
                    "diretrizes_ids": dirs_ag,
                }
            )

        return pareceres


class ModeloIAServiceStub(GroqModeloIAService):
    """Alias de compatibilidade apontando para GroqModeloIAService (fallback determinístico se sem chave)."""

    def __init__(self) -> None:
        super().__init__(api_key="")
