-- =============================================================================
-- 02_ddl_staging_auditoria.sql
-- Tabelas de Staging (STG_*) sem FKs rígidas + Auditoria de Rejeições ETL
-- =============================================================================

DROP TABLE IF EXISTS etl_audit_log CASCADE;
DROP TABLE IF EXISTS stg_medicamento CASCADE;
DROP TABLE IF EXISTS stg_exame_clinico CASCADE;
DROP TABLE IF EXISTS stg_atendimento CASCADE;
DROP TABLE IF EXISTS stg_paciente CASCADE;
DROP TABLE IF EXISTS stg_lota CASCADE;
DROP TABLE IF EXISTS stg_medico CASCADE;
DROP TABLE IF EXISTS stg_unidade_saude CASCADE;

CREATE TABLE stg_unidade_saude (
    co_cnes VARCHAR(30),
    no_fantasia VARCHAR(255),
    codigo_municipio VARCHAR(20),
    carregado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE stg_medico (
    crm VARCHAR(30),
    nome_medico VARCHAR(200),
    especialidade VARCHAR(120),
    carregado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE stg_lota (
    crm VARCHAR(30),
    co_cnes VARCHAR(30),
    carregado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE stg_paciente (
    subject_id VARCHAR(30),
    idade VARCHAR(20),
    genero VARCHAR(30),
    alergias_brutas TEXT,
    carregado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE stg_atendimento (
    hadm_id VARCHAR(30),
    subject_id VARCHAR(30),
    crm VARCHAR(30),
    co_cnes VARCHAR(30),
    admittime VARCHAR(40),
    dischtime VARCHAR(40),
    motivo_admissao VARCHAR(500),
    carregado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE stg_exame_clinico (
    hadm_id VARCHAR(30),
    itemid VARCHAR(30),
    item_name VARCHAR(200),
    valuenum VARCHAR(40),
    valueuom VARCHAR(40),
    charttime VARCHAR(40),
    flag_anormal VARCHAR(20),
    carregado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE stg_medicamento (
    num_registro VARCHAR(30),
    nome_produto VARCHAR(255),
    categoria_risco_renal VARCHAR(60),
    situacao_registro VARCHAR(60),
    carregado_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE etl_audit_log (
    id_log SERIAL PRIMARY KEY,
    data_hora TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fonte VARCHAR(50) NOT NULL,
    registro_bruto TEXT NOT NULL,
    motivo_rejeicao TEXT NOT NULL
);
