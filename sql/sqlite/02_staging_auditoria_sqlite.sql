-- =============================================================================
-- 02_staging_auditoria_sqlite.sql
-- Tabelas de Staging (STG_*) sem FKs rígidas + Auditoria ETL (SQLite)
-- =============================================================================

DROP TABLE IF EXISTS etl_audit_log;
DROP TABLE IF EXISTS stg_medicamento;
DROP TABLE IF EXISTS stg_exame_clinico;
DROP TABLE IF EXISTS stg_atendimento;
DROP TABLE IF EXISTS stg_paciente;
DROP TABLE IF EXISTS stg_lota;
DROP TABLE IF EXISTS stg_medico;
DROP TABLE IF EXISTS stg_unidade_saude;

CREATE TABLE stg_unidade_saude (
    co_cnes TEXT,
    no_fantasia TEXT,
    codigo_municipio TEXT,
    carregado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE stg_medico (
    crm TEXT,
    nome_medico TEXT,
    especialidade TEXT,
    carregado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE stg_lota (
    crm TEXT,
    co_cnes TEXT,
    carregado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE stg_paciente (
    subject_id TEXT,
    idade TEXT,
    genero TEXT,
    alergias_brutas TEXT,
    carregado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE stg_atendimento (
    hadm_id TEXT,
    subject_id TEXT,
    crm TEXT,
    co_cnes TEXT,
    admittime TEXT,
    dischtime TEXT,
    motivo_admissao TEXT,
    carregado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE stg_exame_clinico (
    hadm_id TEXT,
    itemid TEXT,
    item_name TEXT,
    valuenum TEXT,
    valueuom TEXT,
    charttime TEXT,
    flag_anormal TEXT,
    carregado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE stg_medicamento (
    num_registro TEXT,
    nome_produto TEXT,
    categoria_risco_renal TEXT,
    situacao_registro TEXT,
    carregado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE etl_audit_log (
    id_log INTEGER PRIMARY KEY AUTOINCREMENT,
    data_hora TEXT NOT NULL DEFAULT (datetime('now')),
    fonte TEXT NOT NULL,
    registro_bruto TEXT NOT NULL,
    motivo_rejeicao TEXT NOT NULL
);
