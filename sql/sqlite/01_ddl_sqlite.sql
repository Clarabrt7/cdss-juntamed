-- =============================================================================
-- 01_ddl_sqlite.sql
-- Projeto Físico SQLite - CDSS-JuntaMed (3FN, compatível com migração PostgreSQL)
-- =============================================================================
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS prescreve;
DROP TABLE IF EXISTS medicamento;
DROP TABLE IF EXISTS fundamenta;
DROP TABLE IF EXISTS diretriz_clinica;
DROP TABLE IF EXISTS parecer_agente;
DROP TABLE IF EXISTS agente_ia;
DROP TABLE IF EXISTS sessao_junta;
DROP TABLE IF EXISTS exame_clinico;
DROP TABLE IF EXISTS catalogo_exame;
DROP TABLE IF EXISTS atendimento;
DROP TABLE IF EXISTS paciente_alergia;
DROP TABLE IF EXISTS paciente;
DROP TABLE IF EXISTS lota;
DROP TABLE IF EXISTS medico;
DROP TABLE IF EXISTS unidade_saude;

-- 1. UNIDADE_SAUDE (Forte - Fonte: OpenDataSUS / CNES)
CREATE TABLE unidade_saude (
    co_cnes TEXT PRIMARY KEY,
    no_fantasia TEXT NOT NULL,
    codigo_municipio TEXT
);

-- 2. MEDICO (Forte - Fonte: OpenDataSUS / CNES)
CREATE TABLE medico (
    crm TEXT PRIMARY KEY,
    nome_medico TEXT NOT NULL,
    especialidade TEXT NOT NULL DEFAULT 'CLINICA MEDICA'
);

-- 3. LOTA (Relacionamento N:M entre MEDICO e UNIDADE_SAUDE - Regra R1)
CREATE TABLE lota (
    crm TEXT NOT NULL REFERENCES medico(crm) ON DELETE CASCADE,
    co_cnes TEXT NOT NULL REFERENCES unidade_saude(co_cnes) ON DELETE CASCADE,
    PRIMARY KEY (crm, co_cnes)
);

-- 4. PACIENTE (Forte)
CREATE TABLE paciente (
    subject_id INTEGER PRIMARY KEY,
    idade INTEGER NOT NULL,
    genero TEXT NOT NULL DEFAULT 'NAO_INFORMADO'
);

-- 4b. PACIENTE_ALERGIA (1FN - Elimina atributo multivalorado)
CREATE TABLE paciente_alergia (
    subject_id INTEGER NOT NULL REFERENCES paciente(subject_id) ON DELETE CASCADE,
    alergia TEXT NOT NULL,
    PRIMARY KEY (subject_id, alergia)
);

-- 5. ATENDIMENTO (Forte - Regras R1, R2, R3)
CREATE TABLE atendimento (
    hadm_id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER NOT NULL REFERENCES paciente(subject_id),
    crm TEXT NOT NULL REFERENCES medico(crm),
    co_cnes TEXT NOT NULL REFERENCES unidade_saude(co_cnes),
    admittime TEXT NOT NULL DEFAULT (datetime('now')),
    dischtime TEXT,
    motivo_admissao TEXT NOT NULL DEFAULT 'ADMISSAO HOSPITALAR',
    escore_sofa INTEGER NOT NULL DEFAULT 0
);

-- 6a. CATALOGO_EXAME (3FN - Elimina dependência transitiva itemid -> item_name)
CREATE TABLE catalogo_exame (
    itemid INTEGER PRIMARY KEY,
    item_name TEXT NOT NULL,
    valueuom_padrao TEXT NOT NULL DEFAULT 'UNID_NAO_INFORMADA'
);

-- 6b. EXAME_CLINICO (Fraca, dependente de ATENDIMENTO - Regra R4)
CREATE TABLE exame_clinico (
    hadm_id INTEGER NOT NULL REFERENCES atendimento(hadm_id) ON DELETE CASCADE,
    seq_exame INTEGER NOT NULL,
    itemid INTEGER NOT NULL REFERENCES catalogo_exame(itemid),
    valuenum REAL,
    valueuom TEXT NOT NULL DEFAULT 'UNID_NAO_INFORMADA',
    charttime TEXT NOT NULL,
    flag_anormal INTEGER NOT NULL DEFAULT 0 CHECK (flag_anormal IN (0, 1)),
    PRIMARY KEY (hadm_id, seq_exame)
);

-- 7. SESSAO_JUNTA (Forte - Regra R5)
CREATE TABLE sessao_junta (
    id_sessao INTEGER PRIMARY KEY AUTOINCREMENT,
    hadm_id INTEGER NOT NULL REFERENCES atendimento(hadm_id) ON DELETE CASCADE,
    data_hora_abertura TEXT NOT NULL DEFAULT (datetime('now')),
    status_sessao TEXT NOT NULL DEFAULT 'CONCLUIDA',
    indice_discordancia REAL NOT NULL DEFAULT 0.0
);

-- 8. AGENTE_IA (Forte)
CREATE TABLE agente_ia (
    id_agente INTEGER PRIMARY KEY AUTOINCREMENT,
    nome_agente TEXT NOT NULL,
    tipo_agente TEXT NOT NULL
);

-- 9. PARECER_AGENTE (Fraca, dependente de SESSAO_JUNTA - Regra R6)
CREATE TABLE parecer_agente (
    id_sessao INTEGER NOT NULL REFERENCES sessao_junta(id_sessao) ON DELETE CASCADE,
    num_parecer INTEGER NOT NULL,
    id_agente INTEGER NOT NULL REFERENCES agente_ia(id_agente),
    texto_parecer TEXT NOT NULL,
    hipotese_diagnostica TEXT NOT NULL,
    risco_detectado TEXT NOT NULL,
    PRIMARY KEY (id_sessao, num_parecer)
);

-- 10. DIRETRIZ_CLINICA (Forte - Protocolos CONITEC/SUS)
CREATE TABLE diretriz_clinica (
    id_diretriz INTEGER PRIMARY KEY AUTOINCREMENT,
    titulo_protocolo TEXT NOT NULL,
    url_protocolo TEXT NOT NULL DEFAULT 'https://www.gov.br/conitec/pt-br'
);

-- 11. FUNDAMENTA (Relacionamento N:M entre PARECER_AGENTE e DIRETRIZ_CLINICA - Regra R7)
CREATE TABLE fundamenta (
    id_sessao INTEGER NOT NULL,
    num_parecer INTEGER NOT NULL,
    id_diretriz INTEGER NOT NULL REFERENCES diretriz_clinica(id_diretriz),
    PRIMARY KEY (id_sessao, num_parecer, id_diretriz),
    FOREIGN KEY (id_sessao, num_parecer)
        REFERENCES parecer_agente(id_sessao, num_parecer)
        ON DELETE CASCADE
);

-- 12. MEDICAMENTO (Forte - Fonte: ANVISA)
CREATE TABLE medicamento (
    num_registro TEXT PRIMARY KEY,
    nome_produto TEXT NOT NULL,
    categoria_risco_renal TEXT NOT NULL DEFAULT 'BAIXO',
    situacao_registro TEXT NOT NULL DEFAULT 'VALIDO'
);

-- 13. PRESCREVE (Relacionamento N:M entre ATENDIMENTO e MEDICAMENTO - Regra R8)
CREATE TABLE prescreve (
    hadm_id INTEGER NOT NULL REFERENCES atendimento(hadm_id) ON DELETE CASCADE,
    num_registro TEXT NOT NULL REFERENCES medicamento(num_registro),
    data_prescricao TEXT NOT NULL DEFAULT (datetime('now')),
    posologia TEXT NOT NULL,
    alerta_renal INTEGER NOT NULL DEFAULT 0 CHECK (alerta_renal IN (0, 1)),
    PRIMARY KEY (hadm_id, num_registro, data_prescricao)
);
