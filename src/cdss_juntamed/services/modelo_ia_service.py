"""Stub do modelo de IA: implemente aqui o seu modelo (ex.: Groq + fallback)."""

from typing import Optional


class ModeloIAServiceStub:
    """Contrato esperado por ConvocarJuntaUseCase (ModeloIAPort).

    Retorno esperado de `gerar_parecer`:
        {
            "modo_ia": "groq_llm" | "fallback_deterministico",
            "pareceres": [
                {
                    "id_agente": int,              # id existente em agente_ia (R6)
                    "hipotese_diagnostica": str,
                    "risco_detectado": "BAIXO" | "MODERADO" | "ALTO" | "CRITICO",
                    "texto_parecer": str,
                    "diretrizes_ids": list[int],   # >= 1 id existente em diretriz_clinica (R7)
                },
                ...  # mínimo 2 pareceres (R6)
            ],
        }
    """

    def gerar_parecer(
        self,
        hadm_id: int,
        hipotese: str,
        exames: list[dict],
        alergias: Optional[list[str]] = None,
        agentes: Optional[list[dict]] = None,
        diretrizes: Optional[list[dict]] = None,
    ) -> dict:
        _ = (hadm_id, hipotese, exames, alergias, agentes, diretrizes)
        raise NotImplementedError(
            "Implementação do modelo de IA deixada para você em services/modelo_ia_service.py."
        )
