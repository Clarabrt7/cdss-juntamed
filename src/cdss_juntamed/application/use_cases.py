"""Casos de uso da camada Application."""

from typing import Optional

from cdss_juntamed.domain import (
    BancoPort,
    BusinessRuleError,
    FonteWebPort,
    ModeloIAPort,
    NotFoundError,
    ValidationError,
)


def _validar_id_positivo(valor: int, campo: str) -> None:
    if valor <= 0:
        raise ValidationError(f"{campo} deve ser maior que zero.")


def _validar_limite(limite: int, maximo: int = 100) -> None:
    if not (1 <= limite <= maximo):
        raise ValidationError(f"limite deve estar entre 1 e {maximo}.")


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
        _validar_limite(limite)
        return self._banco.listar_unidades(limite=limite)


class ConsultarCorpoClinicoUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(
        self,
        crm: Optional[str] = None,
        co_cnes: Optional[str] = None,
        limite: int = 50,
    ) -> list[dict]:
        _validar_limite(limite)
        crm_limpo = crm.strip() if crm else None
        cnes_limpo = co_cnes.strip() if co_cnes else None
        return self._banco.consultar_corpo_clinico(
            crm=crm_limpo,
            co_cnes=cnes_limpo,
            limite=limite,
        )


class ListarAtendimentosUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(self, limite: int = 50) -> list[dict]:
        _validar_limite(limite)
        return self._banco.listar_atendimentos(limite=limite)


class AbrirAtendimentoUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(self, dados: dict) -> dict:
        subject_id = int(dados.get("subject_id") or 0)
        _validar_id_positivo(subject_id, "subject_id")
        crm = str(dados.get("crm") or "").strip()
        co_cnes = str(dados.get("co_cnes") or "").strip()
        motivo = str(dados.get("motivo_admissao") or "").strip()
        if not crm or not co_cnes:
            raise ValidationError("crm e co_cnes são obrigatórios.")
        if len(motivo) < 5:
            raise ValidationError("motivo_admissao deve ter ao menos 5 caracteres.")
        payload = {
            **dados,
            "subject_id": subject_id,
            "crm": crm,
            "co_cnes": co_cnes,
            "motivo_admissao": motivo,
        }
        return self._banco.abrir_atendimento(payload)


class ConsultarHistoricoPacienteUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(self, subject_id: int) -> dict:
        _validar_id_positivo(subject_id, "subject_id")
        historico = self._banco.consultar_historico_paciente(subject_id)
        if historico is None:
            raise NotFoundError(f"Paciente {subject_id} não encontrado.")
        return historico


class ListarExamesCriticosUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(
        self, hadm_id: int, limite: int = 50, apenas_anormais: bool = True
    ) -> list[dict]:
        if hadm_id <= 0 or not (1 <= limite <= 100):
            raise ValidationError("hadm_id deve ser > 0 e limite entre 1 e 100.")
        return self._banco.listar_exames_criticos(
            hadm_id=hadm_id,
            limite=limite,
            apenas_anormais=apenas_anormais,
        )


class RegistrarExameUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(self, hadm_id: int, dados: dict) -> dict:
        _validar_id_positivo(hadm_id, "hadm_id")
        itemid = int(dados.get("itemid") or 0)
        _validar_id_positivo(itemid, "itemid")
        return self._banco.registrar_exame(hadm_id=hadm_id, dados=dados)


class CalcularSofaUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(self, hadm_id: int) -> dict:
        _validar_id_positivo(hadm_id, "hadm_id")
        return self._banco.calcular_escore_sofa(hadm_id)


class ListarMedicamentosUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(
        self, situacao: Optional[str] = None, limite: int = 50
    ) -> list[dict]:
        _validar_limite(limite)
        situacao_limpa = situacao.strip().upper() if situacao else None
        return self._banco.listar_medicamentos(situacao=situacao_limpa, limite=limite)


class ListarPrescricoesUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(self, hadm_id: int, limite: int = 50) -> list[dict]:
        _validar_id_positivo(hadm_id, "hadm_id")
        _validar_limite(limite)
        return self._banco.listar_prescricoes_atendimento(hadm_id=hadm_id, limite=limite)


class ConvocarJuntaUseCase:
    def __init__(self, banco: BancoPort, modelo_ia: ModeloIAPort) -> None:
        self._banco = banco
        self._modelo_ia = modelo_ia

    def executar(
        self,
        hadm_id: int,
        hipotese: str,
        agentes_ids: Optional[list[int]] = None,
    ) -> dict:
        _validar_id_positivo(hadm_id, "hadm_id")
        if not (hipotese or "").strip():
            raise ValidationError("Hipótese diagnóstica é obrigatória.")
        if agentes_ids is not None and len(agentes_ids) < 2:
            raise BusinessRuleError("R6: selecione ao menos 2 agentes para a Junta.")
        exames = self._banco.listar_exames_criticos(hadm_id=hadm_id, limite=20)
        return self._modelo_ia.gerar_parecer(
            hadm_id=hadm_id, hipotese=hipotese.strip(), exames=exames
        )


class ListarJuntasAtendimentoUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(self, hadm_id: int, limite: int = 50) -> list[dict]:
        _validar_id_positivo(hadm_id, "hadm_id")
        _validar_limite(limite)
        return self._banco.listar_juntas_atendimento(hadm_id=hadm_id, limite=limite)


class ConsultarDeliberacoesJuntaUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(self, id_sessao: int) -> dict:
        _validar_id_positivo(id_sessao, "id_sessao")
        sessao = self._banco.consultar_deliberacoes_junta(id_sessao)
        if sessao is None:
            raise NotFoundError(f"Sessão de junta {id_sessao} não encontrada.")
        return sessao


class ValidarSessaoJuntaUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(
        self,
        id_sessao: int,
        validado_por_crm: Optional[str] = None,
        observacao: Optional[str] = None,
    ) -> dict:
        _validar_id_positivo(id_sessao, "id_sessao")
        sessao = self._banco.validar_sessao_junta(
            id_sessao=id_sessao,
            validado_por_crm=validado_por_crm,
            observacao=observacao,
        )
        if sessao is None:
            raise NotFoundError(f"Sessão de junta {id_sessao} não encontrada.")
        return sessao


class BuscarDiretrizesUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(self, termo: str = "") -> list[dict]:
        return self._banco.buscar_diretrizes_clinicas(termo=(termo or "").strip())


class ListarAuditoriaEtlUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(self, fonte: Optional[str] = None, limite: int = 50) -> list[dict]:
        _validar_limite(limite)
        fonte_limpa = fonte.strip().upper() if fonte else None
        return self._banco.listar_auditoria_etl(fonte=fonte_limpa, limite=limite)


class PrescreverComAlertaUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(self, hadm_id: int, num_registro: str, posologia: str) -> dict:
        _validar_id_positivo(hadm_id, "hadm_id")
        if not (posologia or "").strip():
            raise ValidationError("Posologia é obrigatória.")
        med = self._banco.buscar_medicamento(num_registro.strip().upper())
        if med is None:
            raise NotFoundError(f"Medicamento {num_registro} não encontrado.")
        if med["situacao_registro"] != "VALIDO":
            raise BusinessRuleError(f"R8: medicamento {num_registro} não está VALIDO.")

        creatinina = self._banco.buscar_ultima_creatinina(hadm_id)
        alerta = bool(
            med["categoria_risco_renal"] in ("MODERADO", "ALTO")
            and creatinina is not None
            and creatinina > 1.5
        )
        self._banco.registrar_prescricao(hadm_id, med["num_registro"], posologia.strip(), alerta)
        mensagem = (
            f"ALERTA RENAL: risco {med['categoria_risco_renal']} com creatinina {creatinina:.2f} mg/dL (> 1.5)."
            if alerta and creatinina is not None
            else "Prescrição liberada sem alerta renal."
        )
        return {
            "status_prescricao": "GRAVADA",
            "alerta_renal": alerta,
            "creatinina": creatinina,
            "mensagem_orientativa": mensagem,
        }
