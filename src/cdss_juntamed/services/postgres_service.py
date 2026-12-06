"""Serviço de persistência PostgreSQL implementando BancoPort."""

from datetime import datetime
from decimal import Decimal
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


def _inferir_flag_anormal(itemid: int, valuenum: Optional[float]) -> bool:
    if valuenum is None:
        return False
    if itemid == 50912:  # Creatinine (mg/dL)
        return valuenum > 1.5
    if itemid == 50813:  # Lactate (mmol/L)
        return valuenum > 2.0
    if itemid == 51265:  # Platelet Count (K/uL)
        return valuenum < 150.0
    if itemid == 50885:  # Bilirubin, Total (mg/dL)
        return valuenum > 1.2
    if itemid == 51301:  # White Blood Cells (K/uL)
        return valuenum < 4.0 or valuenum > 11.0
    return False


def _classificar_risco_sofa(escore_sofa: int) -> str:
    if escore_sofa >= 15:
        return "CRITICO"
    if escore_sofa >= 10:
        return "ALTO"
    if escore_sofa >= 6:
        return "MODERADO"
    return "BAIXO"


def _normalizar_timestamp(valor: Any) -> datetime:
    if isinstance(valor, datetime):
        return valor.replace(tzinfo=None) if valor.tzinfo is not None else valor
    if isinstance(valor, str) and valor.strip():
        dt = datetime.fromisoformat(valor.strip().replace("Z", "+00:00"))
        return dt.replace(tzinfo=None) if dt.tzinfo is not None else dt
    return datetime.now()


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
                            f"Regra R2: paciente {subject_id} não encontrado."
                        )
                    if not conn.execute(
                        "SELECT 1 FROM medico WHERE crm = %s", (crm,)
                    ).fetchone():
                        raise NotFoundError(f"Regra R3: médico CRM {crm} não encontrado.")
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
                                f"Regra R1 violada: médico {crm} não lotado na unidade {co_cnes}."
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
            else _inferir_flag_anormal(itemid, valuenum)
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
                        "SELECT 1 FROM atendimento WHERE hadm_id = %s", (hadm_id,)
                    ).fetchone():
                        raise NotFoundError(f"Atendimento {hadm_id} não encontrado.")
                    conn.execute(
                        """
                        INSERT INTO prescreve (hadm_id, num_registro, posologia, alerta_renal)
                        VALUES (%s, %s, %s, %s)
                        """,
                        (hadm_id, num_registro, posologia, alerta_renal),
                    )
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
                        "SELECT 1 FROM atendimento WHERE hadm_id = %s", (hadm_id,)
                    ).fetchone():
                        raise NotFoundError(f"Atendimento {hadm_id} não encontrado.")
                    row = conn.execute(
                        "SELECT calcular_escore_gravidade_sofa(%s::int) AS escore_sofa",
                        (hadm_id,),
                    ).fetchone()
            escore = int(row["escore_sofa"]) if row else 0
            return {
                "hadm_id": hadm_id,
                "escore_sofa": escore,
                "risco": _classificar_risco_sofa(escore),
            }
        except psycopg.Error as exc:
            raise _traduzir_erro_pg(exc) from exc

    # Auditoria ETL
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
