"""Casos de uso da camada Application."""

from datetime import datetime
import json
from typing import Any, Optional

from cdss_juntamed.domain import (
    AnvisaFontePort,
    BancoPort,
    BusinessRuleError,
    CoCnes,
    Crm,
    DomainError,
    FonteWebPort,
    MimicFontePort,
    ModeloIAPort,
    MotivoAdmissao,
    NotFoundError,
    NumRegistroAnvisa,
    RiscoDetectado,
    StatusSessao,
    UnidadeSaude,
    ValidationError,
    avaliar_flag_anormal,
    calcular_indice_discordancia,
    validar_id_positivo,
)

from .dtos import (
    AbrirAtendimentoInputDTO,
    PrescreverInputDTO,
    RegistrarExameInputDTO,
    SincronizacaoCnesOutputDTO,
)


def _validar_limite(limite: int, maximo: int = 100) -> int:
    if isinstance(limite, bool) or not isinstance(limite, int) or not (1 <= limite <= maximo):
        raise ValidationError(f"limite deve estar entre 1 e {maximo}.")
    return limite


def _parse_datetime_opcional(valor: Any) -> Optional[datetime]:
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.replace(tzinfo=None) if valor.tzinfo is not None else valor
    if isinstance(valor, str) and valor.strip():
        dt = datetime.fromisoformat(valor.strip().replace("Z", "+00:00"))
        return dt.replace(tzinfo=None) if dt.tzinfo is not None else dt
    return None


class SincronizarCnesUseCase:
    def __init__(self, banco: BancoPort, fonte_web: FonteWebPort) -> None:
        self._banco = banco
        self._fonte_web = fonte_web

    def executar(self, modo: str = "web") -> dict:
        try:
            brutos = self._fonte_web.buscar_unidades_cnes(modo=modo)  # type: ignore[call-arg]
        except TypeError:
            brutos = self._fonte_web.buscar_unidades_cnes()

        validas: list[dict] = []
        rejeicoes: list[dict] = []
        for item in brutos:
            co_cnes = str(item.get("co_cnes") or "").strip()
            if co_cnes.isdigit() and 1 <= len(co_cnes) < 7:
                co_cnes = co_cnes.zfill(7)
            nome = (item.get("no_fantasia") or item.get("nome_razao_social") or "").strip()
            cod_mun = str(item.get("codigo_municipio") or "").strip() or None
            try:
                unidade = UnidadeSaude(
                    co_cnes=co_cnes,
                    no_fantasia=nome[:200],
                    codigo_municipio=cod_mun,
                )
                validas.append(unidade.to_dict())
            except DomainError as exc:
                rejeicoes.append(
                    {
                        "registro_bruto": json.dumps(item, ensure_ascii=False, default=str),
                        "motivo_rejeicao": str(exc),
                    }
                )

        if not validas and modo != "demo":
            try:
                fallback_brutos = self._fonte_web.buscar_unidades_cnes(modo="demo")  # type: ignore[call-arg]
            except TypeError:
                fallback_brutos = []
            for item in fallback_brutos:
                try:
                    unidade = UnidadeSaude(
                        co_cnes=str(item.get("co_cnes") or "").strip(),
                        no_fantasia=str(item.get("no_fantasia") or "").strip()[:200],
                        codigo_municipio=str(item.get("codigo_municipio") or "").strip() or None,
                    )
                    validas.append(unidade.to_dict())
                except DomainError:
                    continue

        medicos: list[dict] = []
        lotacoes: list[dict] = []
        if hasattr(self._fonte_web, "buscar_profissionais_cnes"):
            medicos, lotacoes, rej_prof = self._fonte_web.buscar_profissionais_cnes(validas)
            rejeicoes.extend(rej_prof)

        self._banco.ingerir_lote_cnes_staging(
            unidades=validas,
            medicos=medicos,
            lotacoes=lotacoes,
            rejeicoes=rejeicoes,
        )
        return SincronizacaoCnesOutputDTO(
            unidades_salvas=len(validas),
            rejeitadas=len(rejeicoes),
            medicos_salvos=len(medicos),
            lotacoes_salvas=len(lotacoes),
        ).to_dict()


class CarregarDadosEtlUseCase:
    """Orquestra a carga completa idempotente (CNES -> ANVISA -> MIMIC-IV -> SOFA FN-10)."""

    def __init__(
        self,
        banco: BancoPort,
        fonte_cnes: FonteWebPort,
        fonte_anvisa: AnvisaFontePort,
        fonte_mimic: MimicFontePort,
    ) -> None:
        self._banco = banco
        self._sincronizar_cnes = SincronizarCnesUseCase(banco=banco, fonte_web=fonte_cnes)
        self._fonte_anvisa = fonte_anvisa
        self._fonte_mimic = fonte_mimic

    def executar(
        self,
        modo: str = "auto",
        baixar_fontes: bool = False,
        limite_anvisa: int = 250,
        limite_pacientes: int = 25,
        limite_exames: int = 300,
    ) -> dict:
        modo_norm = (modo or "auto").strip().lower()
        if modo_norm not in ("auto", "web", "local", "demo"):
            raise ValidationError("modo ETL deve ser 'auto', 'web', 'local' ou 'demo'.")

        modo_cnes = "demo" if modo_norm == "demo" else "web"
        res_cnes = self._sincronizar_cnes.executar(modo=modo_cnes)

        medicamentos, rej_anvisa = self._fonte_anvisa.carregar_medicamentos(
            modo=modo_norm,
            baixar_fontes=baixar_fontes,
            limite=limite_anvisa,
        )
        res_anvisa = self._banco.ingerir_lote_anvisa_staging(
            medicamentos=medicamentos,
            rejeicoes=rej_anvisa,
        )

        corpo_clinico = self._banco.consultar_corpo_clinico(limite=100)
        lotacoes_disponiveis = [
            {"crm": item["crm"], "co_cnes": item["co_cnes"]}
            for item in corpo_clinico
        ]

        pacientes, atendimentos, exames, rej_mimic = self._fonte_mimic.carregar_dados_clinicos(
            lotacoes_disponiveis=lotacoes_disponiveis,
            modo=modo_norm,
            baixar_fontes=baixar_fontes,
            limite_pacientes=limite_pacientes,
            limite_exames=limite_exames,
        )
        res_mimic = self._banco.ingerir_lote_mimic_staging(
            pacientes=pacientes,
            atendimentos=atendimentos,
            exames=exames,
            rejeicoes=rej_mimic,
        )

        sofa_recalculados = 0
        for atd in atendimentos:
            try:
                self._banco.calcular_escore_sofa(int(atd["hadm_id"]))
                sofa_recalculados += 1
            except DomainError:
                continue

        total_rejeicoes = (
            int(res_cnes.get("rejeitadas", 0))
            + int(res_anvisa.get("rejeitados", 0))
            + int(res_mimic.get("rejeitados", 0))
        )
        return {
            "modo": modo_norm,
            "cnes": {
                "fonte": "CNES",
                "staging_inseridos": (
                    res_cnes["unidades_salvas"]
                    + res_cnes["medicos_salvos"]
                    + res_cnes["lotacoes_salvas"]
                ),
                "promovidos": (
                    res_cnes["unidades_salvas"]
                    + res_cnes["medicos_salvos"]
                    + res_cnes["lotacoes_salvas"]
                ),
                "rejeitados": res_cnes["rejeitadas"],
                "detalhes": res_cnes,
            },
            "anvisa": res_anvisa,
            "mimic": {
                **res_mimic,
                "detalhes": {
                    "pacientes": len(pacientes),
                    "atendimentos": len(atendimentos),
                    "exames": len(exames),
                },
            },
            "sofa_recalculados": sofa_recalculados,
            "total_rejeicoes": total_rejeicoes,
        }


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
        crm_limpo = Crm(crm).valor if crm and crm.strip() else None
        cnes_limpo = CoCnes(co_cnes).valor if co_cnes and co_cnes.strip() else None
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
        subject_id = validar_id_positivo(int(dados.get("subject_id") or 0), "subject_id")
        crm_vo = Crm(str(dados.get("crm") or ""))
        cnes_vo = CoCnes(str(dados.get("co_cnes") or ""))
        motivo_vo = MotivoAdmissao(str(dados.get("motivo_admissao") or ""))
        hadm_id_raw = dados.get("hadm_id")
        hadm_id = (
            validar_id_positivo(int(hadm_id_raw), "hadm_id")
            if hadm_id_raw is not None
            else None
        )
        dto = AbrirAtendimentoInputDTO(
            subject_id=subject_id,
            crm=crm_vo.valor,
            co_cnes=cnes_vo.valor,
            motivo_admissao=motivo_vo.valor,
            hadm_id=hadm_id,
        )
        return self._banco.abrir_atendimento(dto.to_dict())


class ConsultarHistoricoPacienteUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(self, subject_id: int) -> dict:
        validar_id_positivo(subject_id, "subject_id")
        historico = self._banco.consultar_historico_paciente(subject_id)
        if historico is None:
            raise NotFoundError(f"Paciente {subject_id} não encontrado.", rule_code="R2")

        atendimentos_enriquecidos: list[dict] = []
        for item in historico.get("atendimentos", []):
            admit = _parse_datetime_opcional(item.get("admittime"))
            disch = _parse_datetime_opcional(item.get("dischtime"))
            horas: Optional[float] = None
            if admit is not None and disch is not None and disch >= admit:
                horas = round((disch - admit).total_seconds() / 3600.0, 2)
            atendimentos_enriquecidos.append({**item, "tempo_permanencia_horas": horas})

        return {
            "paciente": historico["paciente"],
            "alergias": historico.get("alergias", []),
            "atendimentos": atendimentos_enriquecidos,
        }


class ListarExamesCriticosUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(
        self, hadm_id: int, limite: int = 50, apenas_anormais: bool = True
    ) -> list[dict]:
        validar_id_positivo(hadm_id, "hadm_id")
        _validar_limite(limite)
        return self._banco.listar_exames_criticos(
            hadm_id=hadm_id,
            limite=limite,
            apenas_anormais=apenas_anormais,
        )


class RegistrarExameUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(self, hadm_id: int, dados: dict) -> dict:
        validar_id_positivo(hadm_id, "hadm_id")
        itemid = validar_id_positivo(int(dados.get("itemid") or 0), "itemid")
        valuenum_raw = dados.get("valuenum")
        valuenum = float(valuenum_raw) if valuenum_raw is not None else None
        flag_informada = dados.get("flag_anormal")
        flag_anormal = (
            bool(flag_informada)
            if flag_informada is not None
            else avaliar_flag_anormal(itemid, valuenum)
        )
        dto = RegistrarExameInputDTO(
            hadm_id=hadm_id,
            itemid=itemid,
            item_name=str(dados.get("item_name") or "").strip() or None,
            valuenum=valuenum,
            valueuom=str(dados.get("valueuom") or "").strip() or "UNID_NAO_INFORMADA",
            charttime=_parse_datetime_opcional(dados.get("charttime")),
            flag_anormal=flag_anormal,
        )
        return self._banco.registrar_exame(hadm_id=hadm_id, dados=dto.to_dict())


class CalcularSofaUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(self, hadm_id: int) -> dict:
        validar_id_positivo(hadm_id, "hadm_id")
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
        validar_id_positivo(hadm_id, "hadm_id")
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
        validar_id_positivo(hadm_id, "hadm_id")
        hipotese_limpa = (hipotese or "").strip()
        if len(hipotese_limpa) < 3:
            raise ValidationError(
                "Hipótese diagnóstica é obrigatória (mínimo 3 caracteres)."
            )
        if agentes_ids is not None:
            agentes_unicos = list(dict.fromkeys(int(a) for a in agentes_ids))
            if len(agentes_unicos) < 2:
                raise BusinessRuleError(
                    "selecione ao menos 2 agentes para a Junta.",
                    rule_code="R6",
                )
            agentes_ids = agentes_unicos

        contexto = self._banco.obter_contexto_junta(
            hadm_id=hadm_id,
            agentes_ids=agentes_ids,
        )
        agentes_disponiveis = {int(a["id_agente"]) for a in contexto.get("agentes", [])}
        diretrizes_disponiveis = {
            int(d["id_diretriz"]) for d in contexto.get("diretrizes", [])
        }
        if len(agentes_disponiveis) < 2:
            raise BusinessRuleError(
                "mínimo de 2 agentes cadastrados/selecionados é obrigatório para a Junta.",
                rule_code="R6",
            )

        resposta_ia = self._modelo_ia.gerar_parecer(
            hadm_id=hadm_id,
            hipotese=hipotese_limpa,
            exames=contexto.get("exames", []),
            alergias=contexto.get("alergias", []),
            agentes=contexto.get("agentes", []),
            diretrizes=contexto.get("diretrizes", []),
        )

        pareceres_brutos = (
            resposta_ia.get("pareceres") if isinstance(resposta_ia, dict) else None
        )
        if not isinstance(pareceres_brutos, list) or len(pareceres_brutos) < 2:
            raise BusinessRuleError(
                "o modelo de IA deve retornar ao menos 2 pareceres.",
                rule_code="R6",
            )

        pareceres_validos: list[dict] = []
        for idx, item in enumerate(pareceres_brutos, start=1):
            id_agente = int(item.get("id_agente") or 0)
            if id_agente not in agentes_disponiveis:
                raise BusinessRuleError(
                    f"parecer {idx} referencia agente {id_agente} inexistente.",
                    rule_code="R6",
                )
            texto = str(item.get("texto_parecer") or "").strip()
            hip_agente = str(item.get("hipotese_diagnostica") or "").strip()
            if not texto or not hip_agente:
                raise ValidationError(
                    f"Parecer {idx} deve informar hipotese_diagnostica e texto_parecer."
                )
            risco_raw = str(item.get("risco_detectado") or "").strip().upper()
            try:
                risco_enum = RiscoDetectado(risco_raw)
            except ValueError as exc:
                raise ValidationError(
                    f"Risco inválido '{risco_raw}' no parecer {idx}."
                ) from exc

            diretrizes_raw = item.get("diretrizes_ids") or []
            diretrizes_ids = [int(d) for d in dict.fromkeys(diretrizes_raw)]
            if not diretrizes_ids or any(
                d not in diretrizes_disponiveis for d in diretrizes_ids
            ):
                raise BusinessRuleError(
                    f"parecer {idx} sem diretriz clínica válida cadastrada (anti-alucinação).",
                    rule_code="R7",
                )

            pareceres_validos.append(
                {
                    "id_agente": id_agente,
                    "hipotese_diagnostica": hip_agente[:200],
                    "risco_detectado": risco_enum.value,
                    "texto_parecer": texto,
                    "diretrizes_ids": diretrizes_ids,
                }
            )

        indice_discordancia, alerta_vies = calcular_indice_discordancia(
            hipotese_assistente=hipotese_limpa,
            pareceres=pareceres_validos,
        )
        risco_elevado = any(
            p["risco_detectado"] in (RiscoDetectado.ALTO.value, RiscoDetectado.CRITICO.value)
            for p in pareceres_validos
        )
        status_sessao = (
            StatusSessao.REQUER_VALIDACAO_MEDICA.value
            if (alerta_vies or risco_elevado)
            else StatusSessao.CONCLUIDA.value
        )

        sessao_persistida = self._banco.registrar_sessao_junta(
            hadm_id=hadm_id,
            status_sessao=status_sessao,
            indice_discordancia=indice_discordancia,
            pareceres=pareceres_validos,
        )
        sessao_persistida["modo_ia"] = resposta_ia.get("modo_ia", "desconhecido")
        return sessao_persistida


class ListarJuntasAtendimentoUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(self, hadm_id: int, limite: int = 50) -> list[dict]:
        validar_id_positivo(hadm_id, "hadm_id")
        _validar_limite(limite)
        return self._banco.listar_juntas_atendimento(hadm_id=hadm_id, limite=limite)


class ConsultarDeliberacoesJuntaUseCase:
    def __init__(self, banco: BancoPort) -> None:
        self._banco = banco

    def executar(self, id_sessao: int) -> dict:
        validar_id_positivo(id_sessao, "id_sessao")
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
        validar_id_positivo(id_sessao, "id_sessao")
        crm_limpo = (
            Crm(validado_por_crm).valor
            if validado_por_crm and validado_por_crm.strip()
            else None
        )
        sessao = self._banco.validar_sessao_junta(
            id_sessao=id_sessao,
            validado_por_crm=crm_limpo,
            observacao=observacao.strip() if observacao else None,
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
        validar_id_positivo(hadm_id, "hadm_id")
        reg_vo = NumRegistroAnvisa(num_registro)
        posologia_limpa = (posologia or "").strip()
        if not (1 <= len(posologia_limpa) <= 200):
            raise ValidationError("Posologia é obrigatória (1 a 200 caracteres).")

        dto = PrescreverInputDTO(
            hadm_id=hadm_id,
            num_registro=reg_vo.valor,
            posologia=posologia_limpa,
        )
        return self._banco.prescrever_com_alerta_atomico(
            hadm_id=dto.hadm_id,
            num_registro=dto.num_registro,
            posologia=dto.posologia,
        )
