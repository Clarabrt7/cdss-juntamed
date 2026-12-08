"""Controlador desacoplado de framework web."""

from typing import Optional

from cdss_juntamed.application import (
    AbrirAtendimentoUseCase,
    BuscarDiretrizesUseCase,
    CalcularSofaUseCase,
    CarregarDadosEtlUseCase,
    ConsultarCorpoClinicoUseCase,
    ConsultarDeliberacoesJuntaUseCase,
    ConsultarHistoricoPacienteUseCase,
    ConvocarJuntaUseCase,
    ListarAtendimentosUseCase,
    ListarAuditoriaEtlUseCase,
    ListarExamesCriticosUseCase,
    ListarJuntasAtendimentoUseCase,
    ListarMedicamentosUseCase,
    ListarPrescricoesUseCase,
    ListarUnidadesUseCase,
    PrescreverComAlertaUseCase,
    RegistrarExameUseCase,
    SincronizarCnesUseCase,
    ValidarSessaoJuntaUseCase,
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
        corpo_clinico_uc: Optional[ConsultarCorpoClinicoUseCase] = None,
        listar_atendimentos_uc: Optional[ListarAtendimentosUseCase] = None,
        abrir_atendimento_uc: Optional[AbrirAtendimentoUseCase] = None,
        historico_paciente_uc: Optional[ConsultarHistoricoPacienteUseCase] = None,
        registrar_exame_uc: Optional[RegistrarExameUseCase] = None,
        calcular_sofa_uc: Optional[CalcularSofaUseCase] = None,
        listar_medicamentos_uc: Optional[ListarMedicamentosUseCase] = None,
        listar_prescricoes_uc: Optional[ListarPrescricoesUseCase] = None,
        listar_juntas_uc: Optional[ListarJuntasAtendimentoUseCase] = None,
        deliberacoes_junta_uc: Optional[ConsultarDeliberacoesJuntaUseCase] = None,
        validar_junta_uc: Optional[ValidarSessaoJuntaUseCase] = None,
        buscar_diretrizes_uc: Optional[BuscarDiretrizesUseCase] = None,
        auditoria_etl_uc: Optional[ListarAuditoriaEtlUseCase] = None,
        carregar_etl_uc: Optional[CarregarDadosEtlUseCase] = None,
    ) -> None:
        self._sincronizar_uc = sincronizar_uc
        self._listar_unidades_uc = listar_unidades_uc
        self._exames_criticos_uc = exames_criticos_uc
        self._convocar_junta_uc = convocar_junta_uc
        self._prescrever_uc = prescrever_uc
        self._db_backend = db_backend

        self._corpo_clinico_uc = corpo_clinico_uc
        self._listar_atendimentos_uc = listar_atendimentos_uc
        self._abrir_atendimento_uc = abrir_atendimento_uc
        self._historico_paciente_uc = historico_paciente_uc
        self._registrar_exame_uc = registrar_exame_uc
        self._calcular_sofa_uc = calcular_sofa_uc
        self._listar_medicamentos_uc = listar_medicamentos_uc
        self._listar_prescricoes_uc = listar_prescricoes_uc
        self._listar_juntas_uc = listar_juntas_uc
        self._deliberacoes_junta_uc = deliberacoes_junta_uc
        self._validar_junta_uc = validar_junta_uc
        self._buscar_diretrizes_uc = buscar_diretrizes_uc
        self._auditoria_etl_uc = auditoria_etl_uc
        self._carregar_etl_uc = carregar_etl_uc

    @staticmethod
    def _exigir_uc(uc: object, nome: str):
        if uc is None:
            raise NotImplementedError(f"Caso de uso '{nome}' não configurado no controller.")
        return uc

    def health(self) -> dict:
        return {"status": "ok", "db_backend": self._db_backend}

    def sincronizar_cnes_web(self) -> dict:
        return self._sincronizar_uc.executar()

    def listar_unidades(self, limite: int = 10) -> list[dict]:
        return self._listar_unidades_uc.executar(limite=limite)

    def consultar_corpo_clinico(
        self,
        crm: Optional[str] = None,
        co_cnes: Optional[str] = None,
        limite: int = 50,
    ) -> list[dict]:
        uc = self._exigir_uc(self._corpo_clinico_uc, "corpo_clinico_uc")
        return uc.executar(crm=crm, co_cnes=co_cnes, limite=limite)

    def listar_atendimentos(self, limite: int = 50) -> list[dict]:
        uc = self._exigir_uc(self._listar_atendimentos_uc, "listar_atendimentos_uc")
        return uc.executar(limite=limite)

    def abrir_atendimento(self, dados: dict) -> dict:
        uc = self._exigir_uc(self._abrir_atendimento_uc, "abrir_atendimento_uc")
        return uc.executar(dados)

    def consultar_historico_paciente(self, subject_id: int) -> dict:
        uc = self._exigir_uc(self._historico_paciente_uc, "historico_paciente_uc")
        return uc.executar(subject_id)

    def listar_exames_criticos(
        self, hadm_id: int, limite: int = 50, apenas_anormais: bool = True
    ) -> dict:
        try:
            return {
                "ok": True,
                "exames": self._exames_criticos_uc.executar(
                    hadm_id=hadm_id,
                    limite=limite,
                    apenas_anormais=apenas_anormais,
                ),
            }
        except DomainError as exc:
            return {
                "ok": False,
                "erro": str(exc),
                "regra": exc.rule_code,
                "_status_code": exc.status_code,
            }

    def registrar_exame(self, hadm_id: int, dados: dict) -> dict:
        uc = self._exigir_uc(self._registrar_exame_uc, "registrar_exame_uc")
        return uc.executar(hadm_id=hadm_id, dados=dados)

    def calcular_sofa(self, hadm_id: int) -> dict:
        uc = self._exigir_uc(self._calcular_sofa_uc, "calcular_sofa_uc")
        return uc.executar(hadm_id=hadm_id)

    def listar_medicamentos(
        self, situacao: Optional[str] = None, limite: int = 50
    ) -> list[dict]:
        uc = self._exigir_uc(self._listar_medicamentos_uc, "listar_medicamentos_uc")
        return uc.executar(situacao=situacao, limite=limite)

    def listar_prescricoes(self, hadm_id: int, limite: int = 50) -> list[dict]:
        uc = self._exigir_uc(self._listar_prescricoes_uc, "listar_prescricoes_uc")
        return uc.executar(hadm_id=hadm_id, limite=limite)

    def convocar_junta(
        self,
        hadm_id: int,
        hipotese: str,
        agentes_ids: Optional[list[int]] = None,
    ) -> dict:
        return self._convocar_junta_uc.executar(
            hadm_id=hadm_id,
            hipotese=hipotese,
            agentes_ids=agentes_ids,
        )

    def listar_juntas_atendimento(self, hadm_id: int, limite: int = 50) -> list[dict]:
        uc = self._exigir_uc(self._listar_juntas_uc, "listar_juntas_uc")
        return uc.executar(hadm_id=hadm_id, limite=limite)

    def consultar_deliberacoes_junta(self, id_sessao: int) -> dict:
        uc = self._exigir_uc(self._deliberacoes_junta_uc, "deliberacoes_junta_uc")
        return uc.executar(id_sessao=id_sessao)

    def validar_sessao_junta(
        self,
        id_sessao: int,
        validado_por_crm: Optional[str] = None,
        observacao: Optional[str] = None,
    ) -> dict:
        uc = self._exigir_uc(self._validar_junta_uc, "validar_junta_uc")
        return uc.executar(
            id_sessao=id_sessao,
            validado_por_crm=validado_por_crm,
            observacao=observacao,
        )

    def buscar_diretrizes(self, termo: str = "") -> list[dict]:
        uc = self._exigir_uc(self._buscar_diretrizes_uc, "buscar_diretrizes_uc")
        return uc.executar(termo=termo)

    def listar_auditoria_etl(
        self, fonte: Optional[str] = None, limite: int = 50
    ) -> list[dict]:
        uc = self._exigir_uc(self._auditoria_etl_uc, "auditoria_etl_uc")
        return uc.executar(fonte=fonte, limite=limite)

    def carregar_dados_etl(
        self,
        modo: str = "auto",
        baixar_fontes: bool = False,
        limite_anvisa: int = 250,
        limite_pacientes: int = 25,
        limite_exames: int = 300,
    ) -> dict:
        uc = self._exigir_uc(self._carregar_etl_uc, "carregar_etl_uc")
        return uc.executar(
            modo=modo,
            baixar_fontes=baixar_fontes,
            limite_anvisa=limite_anvisa,
            limite_pacientes=limite_pacientes,
            limite_exames=limite_exames,
        )

    def prescrever(self, hadm_id: int, num_registro: str, posologia: str) -> dict:
        try:
            return {"ok": True, **self._prescrever_uc.executar(hadm_id, num_registro, posologia)}
        except DomainError as exc:
            return {
                "ok": False,
                "erro": str(exc),
                "regra": exc.rule_code,
                "_status_code": exc.status_code,
            }
