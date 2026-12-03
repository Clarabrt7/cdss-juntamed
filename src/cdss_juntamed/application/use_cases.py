"""Casos de uso base da camada Application (sem DTOs; usando dict/primitivos)."""

from cdss_juntamed.domain import BancoPort, DomainError, FonteWebPort, ModeloIAPort


class SincronizarCnesUseCase:
    def __init__(self, banco: BancoPort, fonte_web: FonteWebPort) -> None:
        self._banco = banco
        self._fonte_web = fonte_web

    def executar(self) -> dict:
        brutos = self._fonte_web.buscar_unidades_cnes()
        validas: list[dict] = []
        rejeitadas = 0
        for item in brutos:
            co_cnes = str(item.get("co_cnes") or "").strip()
            nome = (item.get("no_fantasia") or item.get("nome_razao_social") or "").strip()
            if not co_cnes or not nome:
                rejeitadas += 1
                continue
            validas.append(
                {
                    "co_cnes": co_cnes,
                    "no_fantasia": nome[:200],
                    "codigo_municipio": str(item.get("codigo_municipio") or "").strip() or None,
                }
            )
        return {"unidades_salvas": self._banco.salvar_unidades(validas), "rejeitadas": rejeitadas}


class ListarUnidadesUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(self, limite: int = 10) -> list[dict]:
        return self._banco.listar_unidades(limite=limite)


class ListarExamesCriticosUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(self, hadm_id: int, limite: int = 50) -> list[dict]:
        if hadm_id <= 0 or not (1 <= limite <= 100):
            raise DomainError("hadm_id deve ser > 0 e limite entre 1 e 100.")
        return self._banco.listar_exames_criticos(hadm_id=hadm_id, limite=limite)


class ConvocarJuntaUseCase:
    def __init__(self, banco: BancoPort, modelo_ia: ModeloIAPort) -> None:
        self._banco = banco
        self._modelo_ia = modelo_ia

    def executar(self, hadm_id: int, hipotese: str) -> dict:
        exames = self._banco.listar_exames_criticos(hadm_id=hadm_id, limite=20)
        return self._modelo_ia.gerar_parecer(hadm_id=hadm_id, hipotese=hipotese, exames=exames)


class PrescreverComAlertaUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(self, hadm_id: int, num_registro: str, posologia: str) -> dict:
        if not (posologia or "").strip():
            raise DomainError("Posologia é obrigatória.")
        med = self._banco.buscar_medicamento(num_registro.strip().upper())
        if med is None:
            raise DomainError(f"Medicamento {num_registro} não encontrado.")
        if med["situacao_registro"] != "VALIDO":
            raise DomainError(f"R8: medicamento {num_registro} não está VALIDO.")

        creatinina = self._banco.buscar_ultima_creatinina(hadm_id)
        alerta = bool(
            med["categoria_risco_renal"] in ("MODERADO", "ALTO")
            and creatinina is not None
            and creatinina > 1.5
        )
        self._banco.registrar_prescricao(hadm_id, med["num_registro"], posologia.strip(), alerta)
        return {
            "status_prescricao": "GRAVADA",
            "alerta_renal": alerta,
            "creatinina": creatinina,
        }
