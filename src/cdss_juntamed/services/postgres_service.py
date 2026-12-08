"""Serviço de persistência PostgreSQL implementando BancoPort."""

from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path
from typing import Any, Optional

import psycopg
from psycopg import conninfo, errors as pg_errors
from psycopg.rows import dict_row

from cdss_juntamed.domain import (
    BusinessRuleError,
    ConflictError,
    DomainError,
    NotFoundError,
    ValidationError,
    avaliar_flag_anormal,
    calcular_sofa_laboratorial,
    classificar_risco_sofa,
)


def _normalizar_valor(valor: Any) -> Any:
    if isinstance(valor, Decimal):
        return float(valor)
    return valor


def _normalizar_linha(row: dict[str, Any]) -> dict[str, Any]:
    return {chave: _normalizar_valor(valor) for chave, valor in row.items()}


def _traduzir_erro_pg(exc: psycopg.Error) -> DomainError:
    diag = getattr(exc, "diag", None)
    msg_primary = getattr(diag, "message_primary", None) or str(exc)
    msg_detail = getattr(diag, "message_detail", None)
    msg_limpa = msg_primary.strip()
    msg_lower = msg_limpa.lower()

    if isinstance(exc, pg_errors.RaiseException):
        if any(
            termo in msg_lower
            for termo in ("não encontrado", "nao encontrado", "não encontrada", "inexistente")
        ):
            return NotFoundError(msg_limpa)
        if any(termo in msg_lower for termo in ("regra r", "spec ", "violad")):
            return BusinessRuleError(msg_limpa)
        return ValidationError(msg_limpa)

    if isinstance(exc, pg_errors.UniqueViolation):
        detalhe = msg_detail or msg_limpa
        return ConflictError(f"Conflito de unicidade no PostgreSQL: {detalhe}")

    if isinstance(exc, pg_errors.ForeignKeyViolation):
        detalhe = msg_detail or msg_limpa
        return BusinessRuleError(f"Violação de integridade referencial: {detalhe}")

    if isinstance(exc, (pg_errors.CheckViolation, pg_errors.NotNullViolation)):
        return ValidationError(f"Dados inválidos para persistência: {msg_limpa}")

    return DomainError(f"Erro ao operar no PostgreSQL: {msg_limpa}")


def _normalizar_timestamp(valor: Any) -> datetime:
    if isinstance(valor, datetime):
        return valor.replace(tzinfo=None) if valor.tzinfo is not None else valor
    if isinstance(valor, str) and valor.strip():
        dt = datetime.fromisoformat(valor.strip().replace("Z", "+00:00"))
        return dt.replace(tzinfo=None) if dt.tzinfo is not None else dt
    return datetime.now()


def _montar_deliberacoes_junta(
    conn: psycopg.Connection[dict[str, Any]], id_sessao: int
) -> Optional[dict]:
    sessao_row = conn.execute(
        """
        SELECT id_sessao, hadm_id, data_hora_abertura, status_sessao, indice_discordancia
        FROM sessao_junta
        WHERE id_sessao = %s
        """,
        (id_sessao,),
    ).fetchone()
    if sessao_row is None:
        return None

    rows = conn.execute(
        """
        SELECT pa.num_parecer,
               ag.id_agente,
               ag.nome_agente,
               ag.tipo_agente,
               pa.hipotese_diagnostica,
               pa.risco_detectado,
               pa.texto_parecer,
               d.id_diretriz,
               d.titulo_protocolo,
               d.url_protocolo
        FROM parecer_agente pa
        JOIN agente_ia ag ON ag.id_agente = pa.id_agente
        LEFT JOIN fundamenta f
               ON f.id_sessao = pa.id_sessao AND f.num_parecer = pa.num_parecer
        LEFT JOIN diretriz_clinica d ON d.id_diretriz = f.id_diretriz
        WHERE pa.id_sessao = %s
        ORDER BY pa.num_parecer, d.id_diretriz
        """,
        (id_sessao,),
    ).fetchall()

    sessao = _normalizar_linha(sessao_row)
    pareceres_por_num: dict[int, dict[str, Any]] = {}
    for r in rows:
        num = int(r["num_parecer"])
        if num not in pareceres_por_num:
            pareceres_por_num[num] = {
                "num_parecer": num,
                "id_agente": r["id_agente"],
                "nome_agente": r["nome_agente"],
                "tipo_agente": r["tipo_agente"],
                "hipotese_diagnostica": r["hipotese_diagnostica"],
                "risco_detectado": r["risco_detectado"],
                "texto_parecer": r["texto_parecer"],
                "diretrizes": [],
            }
        if r["id_diretriz"] is not None:
            pareceres_por_num[num]["diretrizes"].append(
                {
                    "id_diretriz": r["id_diretriz"],
                    "titulo_protocolo": r["titulo_protocolo"],
                    "url_protocolo": r["url_protocolo"],
                }
            )

    return {
        "sessao": sessao,
        "alerta_vies_ancoragem": float(sessao["indice_discordancia"]) > 60.0,
        "pareceres": list(pareceres_por_num.values()),
    }


def _inserir_auditoria_etl(
    conn: psycopg.Connection[dict[str, Any]], fonte: str, rejeicoes: list[dict]
) -> int:
    if not rejeicoes:
        return 0
    linhas = [
        {
            "fonte": fonte.strip().upper(),
            "registro_bruto": str(
                r.get("registro_bruto")
                if r.get("registro_bruto") is not None
                else json.dumps(r, ensure_ascii=False, default=str)
            ),
            "motivo_rejeicao": str(r.get("motivo_rejeicao") or "Registro inválido"),
        }
        for r in rejeicoes
    ]
    with conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO etl_audit_log (fonte, registro_bruto, motivo_rejeicao)
            VALUES (%(fonte)s, %(registro_bruto)s, %(motivo_rejeicao)s)
            """,
            linhas,
        )
    return len(linhas)


class PostgresBancoService:
    """Adaptador de persistência PostgreSQL usando psycopg (v3)."""

    def __init__(
        self,
        dsn: Optional[str] = None,
        *,
        host: str = "localhost",
        port: int = 5432,
        dbname: str = "cdss_juntamed",
        user: str = "postgres",
        password: str = "postgres",
        sql_dir: Optional[Path] = None,
    ) -> None:
        if dsn:
            self._conninfo = dsn
        else:
            self._conninfo = conninfo.make_conninfo(
                host=host,
                port=port,
                dbname=dbname,
                user=user,
                password=password,
                connect_timeout=5,
            )
        self._sql_dir = sql_dir

    def _conectar(self) -> psycopg.Connection[dict[str, Any]]:
        return psycopg.connect(self._conninfo, row_factory=dict_row)

    def inicializar(self) -> None:
        with self._conectar() as conn:
            row = conn.execute(
                """
                SELECT
                    to_regclass('public.unidade_saude') IS NOT NULL
                    AND to_regclass('public.etl_audit_log') IS NOT NULL AS pronto
                """
            ).fetchone()
            if row and row["pronto"]:
                return
            if self._sql_dir is None or not self._sql_dir.exists():
                raise RuntimeError(
                    "Esquema PostgreSQL não inicializado e diretório 'sql/' não encontrado."
                )
            with conn.transaction():
                for script in sorted(self._sql_dir.glob("*.sql")):
                    conn.execute(script.read_text(encoding="utf-8"))

    def salvar_unidades(self, unidades: list[dict]) -> int:
        if not unidades:
            return 0
        try:
            with self._conectar() as conn:
                with conn.transaction():
                    with conn.cursor() as cur:
                        cur.executemany(
                            """
                            INSERT INTO unidade_saude (co_cnes, no_fantasia, codigo_municipio)
                            VALUES (%(co_cnes)s, %(no_fantasia)s, %(codigo_municipio)s)
                            ON CONFLICT (co_cnes) DO UPDATE SET
                                no_fantasia = EXCLUDED.no_fantasia,
                                codigo_municipio = EXCLUDED.codigo_municipio
                            """,
                            unidades,
                        )
            return len(unidades)
        except psycopg.Error as exc:
            raise _traduzir_erro_pg(exc) from exc

    def listar_unidades(self, limite: int = 10) -> list[dict]:
        with self._conectar() as conn:
            rows = conn.execute(
                """
                SELECT co_cnes, no_fantasia, codigo_municipio
                FROM unidade_saude
                ORDER BY co_cnes
                LIMIT %s
                """,
                (limite,),
            ).fetchall()
        return [_normalizar_linha(r) for r in rows]

    # FN-01
    def consultar_corpo_clinico(
        self,
        crm: Optional[str] = None,
        co_cnes: Optional[str] = None,
        limite: int = 50,
    ) -> list[dict]:
        with self._conectar() as conn:
            if crm:
                rows = conn.execute(
                    """
                    SELECT crm, nome_medico, especialidade, co_cnes, no_fantasia, codigo_municipio
                    FROM autenticar_e_consultar_corpo_clinico(%s::varchar, %s::varchar)
                    LIMIT %s
                    """,
                    (crm, co_cnes, limite),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT m.crm, m.nome_medico, m.especialidade,
                           u.co_cnes, u.no_fantasia, u.codigo_municipio
                    FROM medico m
                    JOIN lota l ON l.crm = m.crm
                    JOIN unidade_saude u ON u.co_cnes = l.co_cnes
                    WHERE (%s::varchar IS NULL OR u.co_cnes = %s::varchar)
                    ORDER BY m.nome_medico, u.co_cnes
                    LIMIT %s
                    """,
                    (co_cnes, co_cnes, limite),
                ).fetchall()
        return [_normalizar_linha(r) for r in rows]

    # FN-02 e listagem de atendimentos
    def listar_atendimentos(self, limite: int = 50) -> list[dict]:
        with self._conectar() as conn:
            rows = conn.execute(
                """
                SELECT hadm_id, subject_id, crm, co_cnes, admittime, dischtime,
                       motivo_admissao, escore_sofa
                FROM atendimento
                ORDER BY admittime DESC, hadm_id DESC
                LIMIT %s
                """,
                (limite,),
            ).fetchall()
        return [_normalizar_linha(r) for r in rows]

    def abrir_atendimento(self, dados: dict) -> dict:
        subject_id = int(dados["subject_id"])
        crm = str(dados["crm"]).strip()
        co_cnes = str(dados["co_cnes"]).strip()
        motivo = str(dados["motivo_admissao"]).strip()
        hadm_id_informado = dados.get("hadm_id")

        try:
            with self._conectar() as conn:
                with conn.transaction():
                    if not conn.execute(
                        "SELECT 1 FROM paciente WHERE subject_id = %s", (subject_id,)
                    ).fetchone():
                        raise NotFoundError(
                            f"Regra R2: paciente {subject_id} não encontrado.",
                            rule_code="R2",
                        )
                    if not conn.execute(
                        "SELECT 1 FROM medico WHERE crm = %s", (crm,)
                    ).fetchone():
                        raise NotFoundError(
                            f"Regra R3: médico CRM {crm} não encontrado.",
                            rule_code="R3",
                        )
                    if not conn.execute(
                        "SELECT 1 FROM unidade_saude WHERE co_cnes = %s", (co_cnes,)
                    ).fetchone():
                        raise NotFoundError(
                            f"Unidade de saúde {co_cnes} não encontrada."
                        )

                    if hadm_id_informado is None:
                        criado = conn.execute(
                            """
                            SELECT hadm_id, admittime
                            FROM abrir_atendimento_clinico(
                                %s::int, %s::varchar, %s::varchar, %s::varchar
                            )
                            """,
                            (subject_id, crm, co_cnes, motivo),
                        ).fetchone()
                        assert criado is not None
                        row = conn.execute(
                            """
                            SELECT hadm_id, subject_id, crm, co_cnes, admittime,
                                   dischtime, motivo_admissao, escore_sofa
                            FROM atendimento
                            WHERE hadm_id = %s
                            """,
                            (criado["hadm_id"],),
                        ).fetchone()
                    else:
                        if not conn.execute(
                            "SELECT 1 FROM lota WHERE crm = %s AND co_cnes = %s",
                            (crm, co_cnes),
                        ).fetchone():
                            raise BusinessRuleError(
                                f"médico {crm} não lotado na unidade {co_cnes}.",
                                rule_code="R1",
                            )
                        row = conn.execute(
                            """
                            INSERT INTO atendimento (
                                hadm_id, subject_id, crm, co_cnes, motivo_admissao, escore_sofa
                            )
                            VALUES (%s, %s, %s, %s, %s, 0)
                            RETURNING hadm_id, subject_id, crm, co_cnes, admittime,
                                      dischtime, motivo_admissao, escore_sofa
                            """,
                            (int(hadm_id_informado), subject_id, crm, co_cnes, motivo),
                        ).fetchone()
                        conn.execute(
                            """
                            SELECT setval(
                                pg_get_serial_sequence('atendimento', 'hadm_id'),
                                GREATEST(COALESCE((SELECT MAX(hadm_id) FROM atendimento), 1), 1)
                            )
                            """
                        )
            assert row is not None
            return _normalizar_linha(row)
        except psycopg.Error as exc:
            raise _traduzir_erro_pg(exc) from exc

    # FN-03
    def consultar_historico_paciente(self, subject_id: int) -> Optional[dict]:
        with self._conectar() as conn:
            paciente = conn.execute(
                "SELECT subject_id, idade, genero FROM paciente WHERE subject_id = %s",
                (subject_id,),
            ).fetchone()
            if paciente is None:
                return None

            alergias = conn.execute(
                """
                SELECT alergia
                FROM paciente_alergia
                WHERE subject_id = %s
                ORDER BY alergia
                """,
                (subject_id,),
            ).fetchall()
            atendimentos = conn.execute(
                """
                SELECT hadm_id, subject_id, crm, co_cnes, admittime, dischtime,
                       motivo_admissao, escore_sofa
                FROM atendimento
                WHERE subject_id = %s
                ORDER BY admittime DESC, hadm_id DESC
                """,
                (subject_id,),
            ).fetchall()

        return {
            "paciente": _normalizar_linha(paciente),
            "alergias": [r["alergia"] for r in alergias],
            "atendimentos": [_normalizar_linha(a) for a in atendimentos],
        }

    # FN-04 e FN-05
    def registrar_exame(self, hadm_id: int, dados: dict) -> dict:
        itemid = int(dados["itemid"])
        valuenum_raw = dados.get("valuenum")
        valuenum = float(valuenum_raw) if valuenum_raw is not None else None
        valueuom = str(dados.get("valueuom") or "").strip() or "UNID_NAO_INFORMADA"
        charttime = _normalizar_timestamp(dados.get("charttime"))
        flag_informada = dados.get("flag_anormal")
        flag_anormal = (
            bool(flag_informada)
            if flag_informada is not None
            else avaliar_flag_anormal(itemid, valuenum)
        )

        try:
            with self._conectar() as conn:
                with conn.transaction():
                    item_name = str(dados.get("item_name") or "").strip()
                    if not item_name:
                        cat = conn.execute(
                            "SELECT item_name FROM catalogo_exame WHERE itemid = %s",
                            (itemid,),
                        ).fetchone()
                        item_name = cat["item_name"] if cat else f"Exame {itemid}"

                    row = conn.execute(
                        """
                        SELECT hadm_id, seq_exame, flag_anormal
                        FROM registrar_resultado_exame(
                            %s::int,
                            %s::int,
                            %s::varchar,
                            %s::numeric,
                            %s::varchar,
                            %s::timestamp,
                            %s::boolean
                        )
                        """,
                        (
                            hadm_id,
                            itemid,
                            item_name,
                            valuenum,
                            valueuom,
                            charttime,
                            flag_anormal,
                        ),
                    ).fetchone()
            assert row is not None
            return _normalizar_linha(row)
        except psycopg.Error as exc:
            raise _traduzir_erro_pg(exc) from exc

    def listar_exames_criticos(
        self, hadm_id: int, limite: int = 50, apenas_anormais: bool = True
    ) -> list[dict]:
        with self._conectar() as conn:
            rows = conn.execute(
                """
                SELECT seq_exame, itemid, item_name, valuenum, valueuom, charttime, flag_anormal
                FROM listar_exames_criticos_atendimento(%s::int, %s::boolean, %s::int)
                """,
                (hadm_id, apenas_anormais, limite),
            ).fetchall()
        return [_normalizar_linha(r) for r in rows]

    # FN-06, FN-08 e validação da junta
    def obter_contexto_junta(
        self, hadm_id: int, agentes_ids: Optional[list[int]] = None
    ) -> dict:
        with self._conectar() as conn:
            atendimento = conn.execute(
                """
                SELECT hadm_id, subject_id, crm, co_cnes, motivo_admissao, escore_sofa
                FROM atendimento
                WHERE hadm_id = %s
                """,
                (hadm_id,),
            ).fetchone()
            if atendimento is None:
                raise NotFoundError(
                    f"Regra R5: atendimento {hadm_id} não encontrado.",
                    rule_code="R5",
                )

            exames = conn.execute(
                """
                SELECT seq_exame, itemid, item_name, valuenum, valueuom, charttime, flag_anormal
                FROM listar_exames_criticos_atendimento(%s::int, FALSE, 20)
                """,
                (hadm_id,),
            ).fetchall()

            alergias = conn.execute(
                """
                SELECT alergia
                FROM paciente_alergia
                WHERE subject_id = %s
                ORDER BY alergia
                """,
                (atendimento["subject_id"],),
            ).fetchall()

            if agentes_ids:
                agentes = conn.execute(
                    """
                    SELECT id_agente, nome_agente, tipo_agente
                    FROM agente_ia
                    WHERE id_agente = ANY(%s)
                    ORDER BY id_agente
                    """,
                    (agentes_ids,),
                ).fetchall()
            else:
                agentes = conn.execute(
                    """
                    SELECT id_agente, nome_agente, tipo_agente
                    FROM agente_ia
                    ORDER BY id_agente
                    """
                ).fetchall()

            diretrizes = conn.execute(
                """
                SELECT id_diretriz, titulo_protocolo, url_protocolo
                FROM diretriz_clinica
                ORDER BY id_diretriz
                """
            ).fetchall()

        return {
            "atendimento": _normalizar_linha(atendimento),
            "exames": [_normalizar_linha(e) for e in exames],
            "alergias": [a["alergia"] for a in alergias],
            "agentes": [_normalizar_linha(ag) for ag in agentes],
            "diretrizes": [_normalizar_linha(d) for d in diretrizes],
        }

    def registrar_sessao_junta(
        self,
        hadm_id: int,
        status_sessao: str,
        indice_discordancia: float,
        pareceres: list[dict],
    ) -> dict:
        if len(pareceres) < 2:
            raise BusinessRuleError(
                "mínimo de 2 pareceres obrigatórios para a Junta.",
                rule_code="R6",
            )
        try:
            with self._conectar() as conn:
                with conn.transaction():
                    if not conn.execute(
                        "SELECT 1 FROM atendimento WHERE hadm_id = %s FOR SHARE",
                        (hadm_id,),
                    ).fetchone():
                        raise NotFoundError(
                            f"Regra R5: atendimento {hadm_id} não encontrado.",
                            rule_code="R5",
                        )

                    sessao = conn.execute(
                        """
                        INSERT INTO sessao_junta (hadm_id, status_sessao, indice_discordancia)
                        VALUES (%s, %s, %s)
                        RETURNING id_sessao
                        """,
                        (hadm_id, status_sessao, round(float(indice_discordancia), 2)),
                    ).fetchone()
                    assert sessao is not None
                    id_sessao = int(sessao["id_sessao"])

                    for num_parecer, parecer in enumerate(pareceres, start=1):
                        diretrizes_ids = parecer.get("diretrizes_ids") or []
                        if not diretrizes_ids:
                            raise BusinessRuleError(
                                f"parecer {num_parecer} sem diretriz clínica vinculada.",
                                rule_code="R7",
                            )
                        conn.execute(
                            """
                            INSERT INTO parecer_agente (
                                id_sessao, num_parecer, id_agente, texto_parecer,
                                hipotese_diagnostica, risco_detectado
                            )
                            VALUES (%s, %s, %s, %s, %s, %s)
                            """,
                            (
                                id_sessao,
                                num_parecer,
                                int(parecer["id_agente"]),
                                str(parecer["texto_parecer"]),
                                str(parecer["hipotese_diagnostica"]),
                                str(parecer["risco_detectado"]),
                            ),
                        )
                        for id_diretriz in dict.fromkeys(int(d) for d in diretrizes_ids):
                            conn.execute(
                                """
                                INSERT INTO fundamenta (id_sessao, num_parecer, id_diretriz)
                                VALUES (%s, %s, %s)
                                """,
                                (id_sessao, num_parecer, id_diretriz),
                            )

                deliberacoes = _montar_deliberacoes_junta(conn, id_sessao)
                assert deliberacoes is not None
                return deliberacoes
        except psycopg.Error as exc:
            raise _traduzir_erro_pg(exc) from exc

    def listar_juntas_atendimento(
        self, hadm_id: int, limite: int = 50
    ) -> list[dict]:
        with self._conectar() as conn:
            rows = conn.execute(
                """
                SELECT id_sessao, hadm_id, data_hora_abertura, status_sessao, indice_discordancia
                FROM sessao_junta
                WHERE hadm_id = %s
                ORDER BY data_hora_abertura DESC, id_sessao DESC
                LIMIT %s
                """,
                (hadm_id, limite),
            ).fetchall()
        return [_normalizar_linha(r) for r in rows]

    def consultar_deliberacoes_junta(self, id_sessao: int) -> Optional[dict]:
        with self._conectar() as conn:
            return _montar_deliberacoes_junta(conn, id_sessao)

    def validar_sessao_junta(
        self,
        id_sessao: int,
        validado_por_crm: Optional[str] = None,
        observacao: Optional[str] = None,
    ) -> Optional[dict]:
        _ = observacao
        try:
            with self._conectar() as conn:
                with conn.transaction():
                    if validado_por_crm:
                        crm_limpo = validado_por_crm.strip()
                        if not conn.execute(
                            "SELECT 1 FROM medico WHERE crm = %s", (crm_limpo,)
                        ).fetchone():
                            raise NotFoundError(
                                f"Médico CRM {crm_limpo} não encontrado."
                            )

                    row = conn.execute(
                        """
                        UPDATE sessao_junta
                           SET status_sessao = 'VALIDADA_MEDICO'
                         WHERE id_sessao = %s
                        RETURNING id_sessao, hadm_id, data_hora_abertura,
                                  status_sessao, indice_discordancia
                        """,
                        (id_sessao,),
                    ).fetchone()
            return _normalizar_linha(row) if row else None
        except psycopg.Error as exc:
            raise _traduzir_erro_pg(exc) from exc

    # FN-07 e catálogo/histórico de prescrições
    def buscar_ultima_creatinina(self, hadm_id: int) -> Optional[float]:
        with self._conectar() as conn:
            if not conn.execute(
                "SELECT 1 FROM atendimento WHERE hadm_id = %s", (hadm_id,)
            ).fetchone():
                raise NotFoundError(f"Atendimento {hadm_id} não encontrado.")
            row = conn.execute(
                """
                SELECT valuenum
                FROM exame_clinico
                WHERE hadm_id = %s AND itemid = 50912
                ORDER BY charttime DESC, seq_exame DESC
                LIMIT 1
                """,
                (hadm_id,),
            ).fetchone()
        return float(row["valuenum"]) if row and row["valuenum"] is not None else None

    def buscar_medicamento(self, num_registro: str) -> Optional[dict]:
        with self._conectar() as conn:
            row = conn.execute(
                """
                SELECT num_registro, nome_produto, categoria_risco_renal, situacao_registro
                FROM medicamento
                WHERE num_registro = %s
                """,
                (num_registro,),
            ).fetchone()
        return _normalizar_linha(row) if row else None

    def listar_medicamentos(
        self, situacao: Optional[str] = None, limite: int = 50
    ) -> list[dict]:
        with self._conectar() as conn:
            rows = conn.execute(
                """
                SELECT num_registro, nome_produto, categoria_risco_renal, situacao_registro
                FROM medicamento
                WHERE (%s::varchar IS NULL OR situacao_registro = %s::varchar)
                ORDER BY nome_produto
                LIMIT %s
                """,
                (situacao, situacao, limite),
            ).fetchall()
        return [_normalizar_linha(r) for r in rows]

    def listar_prescricoes_atendimento(
        self, hadm_id: int, limite: int = 50
    ) -> list[dict]:
        with self._conectar() as conn:
            rows = conn.execute(
                """
                SELECT hadm_id, num_registro, data_prescricao, posologia, alerta_renal
                FROM prescreve
                WHERE hadm_id = %s
                ORDER BY data_prescricao DESC
                LIMIT %s
                """,
                (hadm_id, limite),
            ).fetchall()
        return [_normalizar_linha(r) for r in rows]

    def registrar_prescricao(
        self, hadm_id: int, num_registro: str, posologia: str, alerta_renal: bool
    ) -> None:
        try:
            with self._conectar() as conn:
                with conn.transaction():
                    if not conn.execute(
                        "SELECT 1 FROM atendimento WHERE hadm_id = %s FOR SHARE",
                        (hadm_id,),
                    ).fetchone():
                        raise NotFoundError(f"Atendimento {hadm_id} não encontrado.")
                    conn.execute(
                        """
                        INSERT INTO prescreve (
                            hadm_id, num_registro, data_prescricao, posologia, alerta_renal
                        )
                        VALUES (%s, %s, CLOCK_TIMESTAMP(), %s, %s)
                        """,
                        (hadm_id, num_registro, posologia, alerta_renal),
                    )
        except psycopg.Error as exc:
            raise _traduzir_erro_pg(exc) from exc

    def prescrever_com_alerta_atomico(
        self, hadm_id: int, num_registro: str, posologia: str
    ) -> dict:
        try:
            with self._conectar() as conn:
                with conn.transaction():
                    if not conn.execute(
                        "SELECT 1 FROM atendimento WHERE hadm_id = %s FOR SHARE",
                        (hadm_id,),
                    ).fetchone():
                        raise NotFoundError(f"Atendimento {hadm_id} não encontrado.")

                    med = conn.execute(
                        """
                        SELECT num_registro, nome_produto, categoria_risco_renal, situacao_registro
                        FROM medicamento
                        WHERE num_registro = %s
                        FOR SHARE
                        """,
                        (num_registro,),
                    ).fetchone()
                    if med is None:
                        raise NotFoundError(
                            f"Medicamento {num_registro} não encontrado."
                        )
                    if med["situacao_registro"] != "VALIDO":
                        raise BusinessRuleError(
                            f"medicamento {num_registro} com situação {med['situacao_registro']}.",
                            rule_code="R8",
                        )

                    creat_row = conn.execute(
                        """
                        SELECT valuenum
                        FROM exame_clinico
                        WHERE hadm_id = %s AND itemid = 50912
                        ORDER BY charttime DESC, seq_exame DESC
                        LIMIT 1
                        FOR SHARE
                        """,
                        (hadm_id,),
                    ).fetchone()
                    creatinina = (
                        float(creat_row["valuenum"])
                        if creat_row and creat_row["valuenum"] is not None
                        else None
                    )
                    alerta = bool(
                        med["categoria_risco_renal"] in ("MODERADO", "ALTO")
                        and creatinina is not None
                        and creatinina > 1.5
                    )
                    mensagem = (
                        f"ALERTA RENAL: risco {med['categoria_risco_renal']} com creatinina {creatinina:.2f} mg/dL (> 1.5). Ajustar dose conforme CONITEC."
                        if alerta and creatinina is not None
                        else "Prescrição liberada sem alerta renal."
                    )

                    conn.execute(
                        """
                        INSERT INTO prescreve (
                            hadm_id, num_registro, data_prescricao, posologia, alerta_renal
                        )
                        VALUES (%s, %s, CLOCK_TIMESTAMP(), %s, %s)
                        """,
                        (hadm_id, med["num_registro"], posologia, alerta),
                    )
            return {
                "status_prescricao": "GRAVADA",
                "alerta_renal": alerta,
                "creatinina": creatinina,
                "nome_produto": med["nome_produto"],
                "categoria_risco_renal": med["categoria_risco_renal"],
                "mensagem_orientativa": mensagem,
            }
        except psycopg.Error as exc:
            raise _traduzir_erro_pg(exc) from exc

    # FN-09
    def buscar_diretrizes_clinicas(self, termo: str = "") -> list[dict]:
        with self._conectar() as conn:
            rows = conn.execute(
                """
                SELECT id_diretriz, titulo_protocolo, url_protocolo
                FROM buscar_diretrizes_clinicas_ativas(%s::varchar)
                """,
                (termo,),
            ).fetchall()
        return [_normalizar_linha(r) for r in rows]

    # FN-10
    def calcular_escore_sofa(self, hadm_id: int) -> dict:
        try:
            with self._conectar() as conn:
                with conn.transaction():
                    if not conn.execute(
                        "SELECT 1 FROM atendimento WHERE hadm_id = %s FOR UPDATE",
                        (hadm_id,),
                    ).fetchone():
                        raise NotFoundError(f"Atendimento {hadm_id} não encontrado.")
                    row = conn.execute(
                        "SELECT calcular_escore_gravidade_sofa(%s::int) AS escore_sofa",
                        (hadm_id,),
                    ).fetchone()
                    exames = conn.execute(
                        """
                        SELECT seq_exame, itemid, valuenum, charttime
                        FROM exame_clinico
                        WHERE hadm_id = %s
                          AND itemid IN (50912, 51265, 50885, 50813, 51301)
                        ORDER BY charttime DESC, seq_exame DESC
                        """,
                        (hadm_id,),
                    ).fetchall()
            escore = int(row["escore_sofa"]) if row else 0
            detalhes = calcular_sofa_laboratorial([_normalizar_linha(e) for e in exames])
            return {
                "hadm_id": hadm_id,
                "escore_sofa": escore,
                "risco": classificar_risco_sofa(escore),
                "subescores": detalhes["subescores"],
            }
        except psycopg.Error as exc:
            raise _traduzir_erro_pg(exc) from exc

    # Auditoria e Staging ETL
    def listar_auditoria_etl(
        self, fonte: Optional[str] = None, limite: int = 50
    ) -> list[dict]:
        with self._conectar() as conn:
            rows = conn.execute(
                """
                SELECT id_log, data_hora, fonte, registro_bruto, motivo_rejeicao
                FROM etl_audit_log
                WHERE (%s::varchar IS NULL OR UPPER(fonte) = %s::varchar)
                ORDER BY data_hora DESC, id_log DESC
                LIMIT %s
                """,
                (fonte, fonte, limite),
            ).fetchall()
        return [_normalizar_linha(r) for r in rows]

    def registrar_auditoria_etl(self, fonte: str, rejeicoes: list[dict]) -> int:
        if not rejeicoes:
            return 0
        try:
            with self._conectar() as conn:
                with conn.transaction():
                    return _inserir_auditoria_etl(conn, fonte, rejeicoes)
        except psycopg.Error as exc:
            raise _traduzir_erro_pg(exc) from exc

    def ingerir_lote_cnes_staging(
        self,
        unidades: list[dict],
        medicos: list[dict],
        lotacoes: list[dict],
        rejeicoes: list[dict],
    ) -> dict:
        try:
            with self._conectar() as conn:
                with conn.transaction():
                    with conn.cursor() as cur:
                        if unidades:
                            cur.executemany(
                                """
                                INSERT INTO stg_unidade_saude (co_cnes, no_fantasia, codigo_municipio)
                                VALUES (%(co_cnes)s, %(no_fantasia)s, %(codigo_municipio)s)
                                """,
                                unidades,
                            )
                            cur.executemany(
                                """
                                INSERT INTO unidade_saude (co_cnes, no_fantasia, codigo_municipio)
                                VALUES (%(co_cnes)s, %(no_fantasia)s, %(codigo_municipio)s)
                                ON CONFLICT (co_cnes) DO UPDATE SET
                                    no_fantasia = EXCLUDED.no_fantasia,
                                    codigo_municipio = EXCLUDED.codigo_municipio
                                """,
                                unidades,
                            )
                        if medicos:
                            cur.executemany(
                                """
                                INSERT INTO stg_medico (crm, nome_medico, especialidade)
                                VALUES (%(crm)s, %(nome_medico)s, %(especialidade)s)
                                """,
                                medicos,
                            )
                            cur.executemany(
                                """
                                INSERT INTO medico (crm, nome_medico, especialidade)
                                VALUES (%(crm)s, %(nome_medico)s, %(especialidade)s)
                                ON CONFLICT (crm) DO UPDATE SET
                                    nome_medico = EXCLUDED.nome_medico,
                                    especialidade = EXCLUDED.especialidade
                                """,
                                medicos,
                            )
                        if lotacoes:
                            cur.executemany(
                                """
                                INSERT INTO stg_lota (crm, co_cnes)
                                VALUES (%(crm)s, %(co_cnes)s)
                                """,
                                lotacoes,
                            )
                            cur.executemany(
                                """
                                INSERT INTO lota (crm, co_cnes)
                                VALUES (%(crm)s, %(co_cnes)s)
                                ON CONFLICT (crm, co_cnes) DO NOTHING
                                """,
                                lotacoes,
                            )
                    rej = _inserir_auditoria_etl(conn, "CNES", rejeicoes)
            return {
                "fonte": "CNES",
                "staging_inseridos": len(unidades) + len(medicos) + len(lotacoes),
                "promovidos": len(unidades) + len(medicos) + len(lotacoes),
                "rejeitados": rej,
            }
        except psycopg.Error as exc:
            raise _traduzir_erro_pg(exc) from exc

    def ingerir_lote_anvisa_staging(
        self, medicamentos: list[dict], rejeicoes: list[dict]
    ) -> dict:
        try:
            with self._conectar() as conn:
                with conn.transaction():
                    with conn.cursor() as cur:
                        if medicamentos:
                            cur.executemany(
                                """
                                INSERT INTO stg_medicamento (
                                    num_registro, nome_produto, categoria_risco_renal, situacao_registro
                                )
                                VALUES (
                                    %(num_registro)s, %(nome_produto)s,
                                    %(categoria_risco_renal)s, %(situacao_registro)s
                                )
                                """,
                                medicamentos,
                            )
                            cur.executemany(
                                """
                                INSERT INTO medicamento (
                                    num_registro, nome_produto, categoria_risco_renal, situacao_registro
                                )
                                VALUES (
                                    %(num_registro)s, %(nome_produto)s,
                                    %(categoria_risco_renal)s, %(situacao_registro)s
                                )
                                ON CONFLICT (num_registro) DO UPDATE SET
                                    nome_produto = EXCLUDED.nome_produto,
                                    categoria_risco_renal = EXCLUDED.categoria_risco_renal,
                                    situacao_registro = EXCLUDED.situacao_registro
                                """,
                                medicamentos,
                            )
                    rej = _inserir_auditoria_etl(conn, "ANVISA", rejeicoes)
            return {
                "fonte": "ANVISA",
                "staging_inseridos": len(medicamentos),
                "promovidos": len(medicamentos),
                "rejeitados": rej,
            }
        except psycopg.Error as exc:
            raise _traduzir_erro_pg(exc) from exc

    def ingerir_lote_mimic_staging(
        self,
        pacientes: list[dict],
        atendimentos: list[dict],
        exames: list[dict],
        rejeicoes: list[dict],
    ) -> dict:
        promovidos = 0
        try:
            with self._conectar() as conn:
                with conn.transaction():
                    with conn.cursor() as cur:
                        if pacientes:
                            stg_pac = [
                                {
                                    "subject_id": str(p["subject_id"]),
                                    "idade": str(p["idade"]),
                                    "genero": str(p.get("genero") or "NAO_INFORMADO"),
                                    "alergias_brutas": ", ".join(p.get("alergias") or [])
                                    or p.get("alergias_brutas")
                                    or "",
                                }
                                for p in pacientes
                            ]
                            cur.executemany(
                                """
                                INSERT INTO stg_paciente (
                                    subject_id, idade, genero, alergias_brutas
                                )
                                VALUES (
                                    %(subject_id)s, %(idade)s, %(genero)s, %(alergias_brutas)s
                                )
                                """,
                                stg_pac,
                            )
                            cur.executemany(
                                """
                                INSERT INTO paciente (subject_id, idade, genero)
                                VALUES (%(subject_id)s, %(idade)s, %(genero)s)
                                ON CONFLICT (subject_id) DO UPDATE SET
                                    idade = EXCLUDED.idade,
                                    genero = EXCLUDED.genero
                                """,
                                [
                                    {
                                        "subject_id": int(p["subject_id"]),
                                        "idade": int(p["idade"]),
                                        "genero": str(p.get("genero") or "NAO_INFORMADO"),
                                    }
                                    for p in pacientes
                                ],
                            )
                            alergias_1fn = [
                                {"subject_id": int(p["subject_id"]), "alergia": str(al).strip()}
                                for p in pacientes
                                for al in (p.get("alergias") or [])
                                if str(al).strip()
                            ]
                            if alergias_1fn:
                                cur.executemany(
                                    """
                                    INSERT INTO paciente_alergia (subject_id, alergia)
                                    VALUES (%(subject_id)s, %(alergia)s)
                                    ON CONFLICT (subject_id, alergia) DO NOTHING
                                    """,
                                    alergias_1fn,
                                )
                            promovidos += len(pacientes)

                        if atendimentos:
                            stg_atd = [
                                {
                                    "hadm_id": str(a["hadm_id"]),
                                    "subject_id": str(a["subject_id"]),
                                    "crm": str(a["crm"]),
                                    "co_cnes": str(a["co_cnes"]),
                                    "admittime": str(a["admittime"]),
                                    "dischtime": str(a.get("dischtime") or ""),
                                    "motivo_admissao": str(
                                        a.get("motivo_admissao") or "ADMISSAO HOSPITALAR"
                                    ),
                                }
                                for a in atendimentos
                            ]
                            cur.executemany(
                                """
                                INSERT INTO stg_atendimento (
                                    hadm_id, subject_id, crm, co_cnes,
                                    admittime, dischtime, motivo_admissao
                                )
                                VALUES (
                                    %(hadm_id)s, %(subject_id)s, %(crm)s, %(co_cnes)s,
                                    %(admittime)s, %(dischtime)s, %(motivo_admissao)s
                                )
                                """,
                                stg_atd,
                            )
                            cur.executemany(
                                """
                                INSERT INTO atendimento (
                                    hadm_id, subject_id, crm, co_cnes,
                                    admittime, dischtime, motivo_admissao
                                )
                                VALUES (
                                    %(hadm_id)s, %(subject_id)s, %(crm)s, %(co_cnes)s,
                                    %(admittime)s, %(dischtime)s, %(motivo_admissao)s
                                )
                                ON CONFLICT (hadm_id) DO UPDATE SET
                                    dischtime = COALESCE(EXCLUDED.dischtime, atendimento.dischtime),
                                    motivo_admissao = EXCLUDED.motivo_admissao
                                """,
                                [
                                    {
                                        "hadm_id": int(a["hadm_id"]),
                                        "subject_id": int(a["subject_id"]),
                                        "crm": str(a["crm"]).strip(),
                                        "co_cnes": str(a["co_cnes"]).strip(),
                                        "admittime": _normalizar_timestamp(a.get("admittime")),
                                        "dischtime": (
                                            _normalizar_timestamp(a["dischtime"])
                                            if a.get("dischtime")
                                            else None
                                        ),
                                        "motivo_admissao": str(
                                            a.get("motivo_admissao") or "ADMISSAO HOSPITALAR"
                                        ),
                                    }
                                    for a in atendimentos
                                ],
                            )
                            conn.execute(
                                """
                                SELECT setval(
                                    pg_get_serial_sequence('atendimento', 'hadm_id'),
                                    GREATEST(COALESCE((SELECT MAX(hadm_id) FROM atendimento), 1), 1)
                                )
                                """
                            )
                            promovidos += len(atendimentos)

                        if exames:
                            stg_ex = [
                                {
                                    "hadm_id": str(ex["hadm_id"]),
                                    "itemid": str(ex["itemid"]),
                                    "item_name": str(ex.get("item_name") or f"Exame {ex['itemid']}"),
                                    "valuenum": "" if ex.get("valuenum") is None else str(ex["valuenum"]),
                                    "valueuom": str(ex.get("valueuom") or "UNID_NAO_INFORMADA"),
                                    "charttime": str(ex["charttime"]),
                                    "flag_anormal": str(bool(ex.get("flag_anormal", False))),
                                }
                                for ex in exames
                            ]
                            cur.executemany(
                                """
                                INSERT INTO stg_exame_clinico (
                                    hadm_id, itemid, item_name, valuenum,
                                    valueuom, charttime, flag_anormal
                                )
                                VALUES (
                                    %(hadm_id)s, %(itemid)s, %(item_name)s, %(valuenum)s,
                                    %(valueuom)s, %(charttime)s, %(flag_anormal)s
                                )
                                """,
                                stg_ex,
                            )

                            catalogo_unico = {
                                int(ex["itemid"]): {
                                    "itemid": int(ex["itemid"]),
                                    "item_name": str(
                                        ex.get("item_name") or f"Exame {ex['itemid']}"
                                    )[:150],
                                    "valueuom_padrao": str(
                                        ex.get("valueuom") or "UNID_NAO_INFORMADA"
                                    )[:30]
                                    or "UNID_NAO_INFORMADA",
                                }
                                for ex in exames
                            }
                            cur.executemany(
                                """
                                INSERT INTO catalogo_exame (itemid, item_name, valueuom_padrao)
                                VALUES (%(itemid)s, %(item_name)s, %(valueuom_padrao)s)
                                ON CONFLICT (itemid) DO UPDATE SET
                                    item_name = EXCLUDED.item_name
                                """,
                                list(catalogo_unico.values()),
                            )

                            vistos_lote: set[tuple[int, int, datetime]] = set()
                            seq_por_hadm: dict[int, int] = {}
                            for ex in exames:
                                hadm_id = int(ex["hadm_id"])
                                itemid = int(ex["itemid"])
                                charttime = _normalizar_timestamp(ex.get("charttime"))
                                chave = (hadm_id, itemid, charttime)
                                if chave in vistos_lote:
                                    continue
                                vistos_lote.add(chave)

                                ja_existe = conn.execute(
                                    """
                                    SELECT 1 FROM exame_clinico
                                    WHERE hadm_id = %s AND itemid = %s AND charttime = %s
                                    """,
                                    chave,
                                ).fetchone()
                                if ja_existe:
                                    continue

                                if hadm_id not in seq_por_hadm:
                                    conn.execute(
                                        "SELECT 1 FROM atendimento WHERE hadm_id = %s FOR UPDATE",
                                        (hadm_id,),
                                    )
                                    seq_row = conn.execute(
                                        """
                                        SELECT COALESCE(MAX(seq_exame), 0) AS max_seq
                                        FROM exame_clinico
                                        WHERE hadm_id = %s
                                        """,
                                        (hadm_id,),
                                    ).fetchone()
                                    seq_por_hadm[hadm_id] = int(seq_row["max_seq"]) if seq_row else 0

                                seq_por_hadm[hadm_id] += 1
                                val_raw = ex.get("valuenum")
                                valuenum = float(val_raw) if val_raw is not None else None
                                flag = (
                                    bool(ex["flag_anormal"])
                                    if ex.get("flag_anormal") is not None
                                    else avaliar_flag_anormal(itemid, valuenum)
                                )
                                conn.execute(
                                    """
                                    INSERT INTO exame_clinico (
                                        hadm_id, seq_exame, itemid, valuenum,
                                        valueuom, charttime, flag_anormal
                                    )
                                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                                    """,
                                    (
                                        hadm_id,
                                        seq_por_hadm[hadm_id],
                                        itemid,
                                        valuenum,
                                        str(ex.get("valueuom") or "UNID_NAO_INFORMADA")[:30]
                                        or "UNID_NAO_INFORMADA",
                                        charttime,
                                        flag,
                                    ),
                                )
                                promovidos += 1

                    rej = _inserir_auditoria_etl(conn, "MIMIC-IV", rejeicoes)
            return {
                "fonte": "MIMIC-IV",
                "staging_inseridos": len(pacientes) + len(atendimentos) + len(exames),
                "promovidos": promovidos,
                "rejeitados": rej,
            }
        except psycopg.Error as exc:
            raise _traduzir_erro_pg(exc) from exc
