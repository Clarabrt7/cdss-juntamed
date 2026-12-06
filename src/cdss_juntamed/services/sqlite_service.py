"""Serviço base de persistência SQLite (pronto para migrar para outro SGBD)."""

from pathlib import Path
import sqlite3
from typing import Optional


class SqliteBancoService:
    def __init__(self, db_path: Path, sql_dir: Path) -> None:
        self._db_path = db_path
        self._sql_dir = sql_dir

    def _conectar(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    def inicializar(self) -> None:
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._conectar() as conn:
            existe = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='unidade_saude'"
            ).fetchone()
            if existe:
                return
            for script in sorted(self._sql_dir.glob("*.sql")):
                conn.executescript(script.read_text(encoding="utf-8"))

    def salvar_unidades(self, unidades: list[dict]) -> int:
        if not unidades:
            return 0
        with self._conectar() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.executemany(
                """
                INSERT INTO unidade_saude (co_cnes, no_fantasia, codigo_municipio)
                VALUES (:co_cnes, :no_fantasia, :codigo_municipio)
                ON CONFLICT (co_cnes) DO UPDATE SET
                    no_fantasia = excluded.no_fantasia,
                    codigo_municipio = excluded.codigo_municipio
                """,
                unidades,
            )
            conn.commit()
        return len(unidades)

    def listar_unidades(self, limite: int = 10) -> list[dict]:
        with self._conectar() as conn:
            rows = conn.execute(
                "SELECT co_cnes, no_fantasia, codigo_municipio FROM unidade_saude LIMIT ?",
                (limite,),
            ).fetchall()
        return [dict(r) for r in rows]

    def listar_exames_criticos(
        self, hadm_id: int, limite: int = 50, apenas_anormais: bool = True
    ) -> list[dict]:
        with self._conectar() as conn:
            rows = conn.execute(
                """
                SELECT e.seq_exame, e.itemid, c.item_name, e.valuenum, e.valueuom, e.charttime, e.flag_anormal
                FROM exame_clinico e
                JOIN catalogo_exame c ON c.itemid = e.itemid
                WHERE e.hadm_id = ? AND (? = 0 OR e.flag_anormal = 1)
                ORDER BY e.charttime DESC
                LIMIT ?
                """,
                (hadm_id, 1 if apenas_anormais else 0, limite),
            ).fetchall()
        return [dict(r) for r in rows]

    def buscar_ultima_creatinina(self, hadm_id: int) -> Optional[float]:
        with self._conectar() as conn:
            row = conn.execute(
                """
                SELECT valuenum FROM exame_clinico
                WHERE hadm_id = ? AND itemid = 50912
                ORDER BY charttime DESC LIMIT 1
                """,
                (hadm_id,),
            ).fetchone()
        return float(row["valuenum"]) if row and row["valuenum"] is not None else None

    def buscar_medicamento(self, num_registro: str) -> Optional[dict]:
        with self._conectar() as conn:
            row = conn.execute(
                """
                SELECT num_registro, nome_produto, categoria_risco_renal, situacao_registro
                FROM medicamento WHERE num_registro = ?
                """,
                (num_registro,),
            ).fetchone()
        return dict(row) if row else None

    def registrar_prescricao(
        self, hadm_id: int, num_registro: str, posologia: str, alerta_renal: bool
    ) -> None:
        with self._conectar() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                """
                INSERT INTO prescreve (hadm_id, num_registro, posologia, alerta_renal)
                VALUES (?, ?, ?, ?)
                """,
                (hadm_id, num_registro, posologia, 1 if alerta_renal else 0),
            )
            conn.commit()

    def _nao_suportado_sqlite(self, operacao: str) -> None:
        raise NotImplementedError(
            f"Operação '{operacao}' disponível apenas após migração para PostgresBancoService (DB_BACKEND=postgres)."
        )

    def consultar_corpo_clinico(
        self, crm: Optional[str] = None, co_cnes: Optional[str] = None, limite: int = 50
    ) -> list[dict]:
        self._nao_suportado_sqlite("consultar_corpo_clinico")
        return []

    def listar_atendimentos(self, limite: int = 50) -> list[dict]:
        self._nao_suportado_sqlite("listar_atendimentos")
        return []

    def abrir_atendimento(self, dados: dict) -> dict:
        self._nao_suportado_sqlite("abrir_atendimento")
        return {}

    def consultar_historico_paciente(self, subject_id: int) -> Optional[dict]:
        self._nao_suportado_sqlite("consultar_historico_paciente")
        return None

    def registrar_exame(self, hadm_id: int, dados: dict) -> dict:
        self._nao_suportado_sqlite("registrar_exame")
        return {}

    def calcular_escore_sofa(self, hadm_id: int) -> dict:
        self._nao_suportado_sqlite("calcular_escore_sofa")
        return {}

    def listar_medicamentos(
        self, situacao: Optional[str] = None, limite: int = 50
    ) -> list[dict]:
        self._nao_suportado_sqlite("listar_medicamentos")
        return []

    def listar_prescricoes_atendimento(
        self, hadm_id: int, limite: int = 50
    ) -> list[dict]:
        self._nao_suportado_sqlite("listar_prescricoes_atendimento")
        return []

    def listar_juntas_atendimento(self, hadm_id: int, limite: int = 50) -> list[dict]:
        self._nao_suportado_sqlite("listar_juntas_atendimento")
        return []

    def consultar_deliberacoes_junta(self, id_sessao: int) -> Optional[dict]:
        self._nao_suportado_sqlite("consultar_deliberacoes_junta")
        return None

    def validar_sessao_junta(
        self,
        id_sessao: int,
        validado_por_crm: Optional[str] = None,
        observacao: Optional[str] = None,
    ) -> Optional[dict]:
        self._nao_suportado_sqlite("validar_sessao_junta")
        return None

    def buscar_diretrizes_clinicas(self, termo: str = "") -> list[dict]:
        self._nao_suportado_sqlite("buscar_diretrizes_clinicas")
        return []

    def listar_auditoria_etl(
        self, fonte: Optional[str] = None, limite: int = 50
    ) -> list[dict]:
        self._nao_suportado_sqlite("listar_auditoria_etl")
        return []
