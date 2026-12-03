"""Controlador base desacoplado de framework web (pronto para FastAPI)."""

from cdss_juntamed.application import (
    ConvocarJuntaUseCase,
    ListarExamesCriticosUseCase,
    ListarUnidadesUseCase,
    PrescreverComAlertaUseCase,
    SincronizarCnesUseCase,
)
from cdss_juntamed.domain import DomainError


class CdssController:
    def __init__(
        self,
        sincronizar_uc: SincronizarCnesUseCase,
        listar_unidades_uc: ListarUnidadesUseCase,
        exames_criticos_uc: ListarExamesCriticosUseCase,
        convocar_junta_uc: ConvocarJuntaUseCase,
        prescrever_uc: PrescreverComAlertaUseCase,
        db_backend: str,
    ) -> None:
        self._sincronizar_uc = sincronizar_uc
        self._listar_unidades_uc = listar_unidades_uc
        self._exames_criticos_uc = exames_criticos_uc
        self._convocar_junta_uc = convocar_junta_uc
        self._prescrever_uc = prescrever_uc
        self._db_backend = db_backend

    def health(self) -> dict:
        return {"status": "ok", "db_backend": self._db_backend}

    def sincronizar_cnes_web(self) -> dict:
        return self._sincronizar_uc.executar()

    def listar_unidades(self, limite: int = 10) -> list[dict]:
        return self._listar_unidades_uc.executar(limite=limite)

    def listar_exames_criticos(self, hadm_id: int, limite: int = 50) -> dict:
        try:
            return {"ok": True, "exames": self._exames_criticos_uc.executar(hadm_id, limite)}
        except DomainError as exc:
            return {"ok": False, "erro": str(exc)}

    def convocar_junta(self, hadm_id: int, hipotese: str) -> dict:
        return self._convocar_junta_uc.executar(hadm_id=hadm_id, hipotese=hipotese)

    def prescrever(self, hadm_id: int, num_registro: str, posologia: str) -> dict:
        try:
            return {"ok": True, **self._prescrever_uc.executar(hadm_id, num_registro, posologia)}
        except DomainError as exc:
            return {"ok": False, "erro": str(exc)}
