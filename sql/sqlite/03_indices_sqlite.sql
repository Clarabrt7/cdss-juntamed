-- =============================================================================
-- 03_indices_sqlite.sql
-- Índices de Desempenho SQLite (Spec 1 e FKs críticas)
-- =============================================================================

-- Spec 1 (listar_exames_criticos_atendimento)
CREATE INDEX IF NOT EXISTS idx_exame_clinico_criticos
    ON exame_clinico (hadm_id, flag_anormal, charttime DESC);

CREATE INDEX IF NOT EXISTS idx_exame_clinico_itemid_charttime
    ON exame_clinico (hadm_id, itemid, charttime DESC);

CREATE INDEX IF NOT EXISTS idx_atendimento_subject_id
    ON atendimento (subject_id);

CREATE INDEX IF NOT EXISTS idx_atendimento_crm
    ON atendimento (crm);

CREATE INDEX IF NOT EXISTS idx_atendimento_co_cnes
    ON atendimento (co_cnes);

CREATE INDEX IF NOT EXISTS idx_sessao_junta_hadm_id
    ON sessao_junta (hadm_id);

CREATE INDEX IF NOT EXISTS idx_parecer_agente_id_agente
    ON parecer_agente (id_agente);

CREATE INDEX IF NOT EXISTS idx_prescreve_num_registro
    ON prescreve (num_registro);

CREATE INDEX IF NOT EXISTS idx_medicamento_situacao_risco
    ON medicamento (situacao_registro, categoria_risco_renal);
