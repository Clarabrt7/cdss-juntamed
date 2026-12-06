-- =============================================================================
-- 04_funcoes_transacoes.sql
-- Funções do Catálogo (FN-01 a FN-10), Locks (FOR UPDATE / FOR SHARE) e Trigger R7
-- =============================================================================

-- Constraint Trigger DEFERRABLE para garantir Regra R7 no banco PostgreSQL
CREATE OR REPLACE FUNCTION fn_validar_r7_parecer_diretriz()
RETURNS TRIGGER AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM fundamenta
        WHERE id_sessao = NEW.id_sessao AND num_parecer = NEW.num_parecer
    ) THEN
        RAISE EXCEPTION 'Regra R7 violada: parecer (%, %) sem diretriz clínica vinculada.',
            NEW.id_sessao, NEW.num_parecer;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_parecer_exige_diretriz ON parecer_agente;
CREATE CONSTRAINT TRIGGER trg_parecer_exige_diretriz
    AFTER INSERT ON parecer_agente
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW
    EXECUTE FUNCTION fn_validar_r7_parecer_diretriz();

-- FN-01: autenticar_e_consultar_corpo_clinico
CREATE OR REPLACE FUNCTION autenticar_e_consultar_corpo_clinico(
    p_crm VARCHAR,
    p_co_cnes VARCHAR DEFAULT NULL
)
RETURNS TABLE (
    crm VARCHAR,
    nome_medico VARCHAR,
    especialidade VARCHAR,
    co_cnes VARCHAR,
    no_fantasia VARCHAR,
    codigo_municipio VARCHAR
) AS $$
BEGIN
    RETURN QUERY
    SELECT m.crm, m.nome_medico, m.especialidade,
           u.co_cnes, u.no_fantasia, u.codigo_municipio
    FROM medico m
    JOIN lota l ON l.crm = m.crm
    JOIN unidade_saude u ON u.co_cnes = l.co_cnes
    WHERE m.crm = p_crm
      AND (p_co_cnes IS NULL OR u.co_cnes = p_co_cnes);
END;
$$ LANGUAGE plpgsql;

-- FN-02: abrir_atendimento_clinico
CREATE OR REPLACE FUNCTION abrir_atendimento_clinico(
    p_subject_id INT,
    p_crm VARCHAR,
    p_co_cnes VARCHAR,
    p_motivo_admissao VARCHAR
)
RETURNS TABLE (hadm_id INT, admittime TIMESTAMP) AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM lota WHERE crm = p_crm AND co_cnes = p_co_cnes) THEN
        RAISE EXCEPTION 'Regra R1 violada: médico % não lotado na unidade %.', p_crm, p_co_cnes;
    END IF;

    RETURN QUERY
    INSERT INTO atendimento (subject_id, crm, co_cnes, motivo_admissao, escore_sofa)
    VALUES (p_subject_id, p_crm, p_co_cnes, p_motivo_admissao, 0)
    RETURNING atendimento.hadm_id, atendimento.admittime;
END;
$$ LANGUAGE plpgsql;

-- FN-03: consultar_historico_paciente
CREATE OR REPLACE FUNCTION consultar_historico_paciente(p_subject_id INT)
RETURNS TABLE (
    subject_id INT,
    idade INT,
    genero VARCHAR,
    hadm_id INT,
    admittime TIMESTAMP,
    dischtime TIMESTAMP,
    motivo_admissao VARCHAR,
    escore_sofa INT
) AS $$
BEGIN
    RETURN QUERY
    SELECT p.subject_id, p.idade, p.genero,
           a.hadm_id, a.admittime, a.dischtime, a.motivo_admissao, a.escore_sofa
    FROM paciente p
    LEFT JOIN atendimento a ON a.subject_id = p.subject_id
    WHERE p.subject_id = p_subject_id
    ORDER BY a.admittime DESC NULLS LAST;
END;
$$ LANGUAGE plpgsql;

-- FN-04: registrar_resultado_exame (FOR UPDATE no atendimento para serializar seq_exame)
CREATE OR REPLACE FUNCTION registrar_resultado_exame(
    p_hadm_id INT,
    p_itemid INT,
    p_item_name VARCHAR,
    p_valuenum NUMERIC,
    p_valueuom VARCHAR,
    p_charttime TIMESTAMP,
    p_flag_anormal BOOLEAN DEFAULT FALSE
)
RETURNS TABLE (hadm_id INT, seq_exame INT, flag_anormal BOOLEAN) AS $$
DECLARE
    v_seq INT;
BEGIN
    PERFORM 1 FROM atendimento a WHERE a.hadm_id = p_hadm_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Regra R4 violada: atendimento % inexistente.', p_hadm_id;
    END IF;

    INSERT INTO catalogo_exame (itemid, item_name, valueuom_padrao)
    VALUES (p_itemid, p_item_name, COALESCE(NULLIF(p_valueuom, ''), 'UNID_NAO_INFORMADA'))
    ON CONFLICT (itemid) DO NOTHING;

    SELECT COALESCE(MAX(e.seq_exame), 0) + 1
      INTO v_seq
      FROM exame_clinico e
     WHERE e.hadm_id = p_hadm_id;

    INSERT INTO exame_clinico (hadm_id, seq_exame, itemid, valuenum, valueuom, charttime, flag_anormal)
    VALUES (p_hadm_id, v_seq, p_itemid, p_valuenum, COALESCE(NULLIF(p_valueuom, ''), 'UNID_NAO_INFORMADA'), p_charttime, p_flag_anormal);

    RETURN QUERY SELECT p_hadm_id, v_seq, p_flag_anormal;
END;
$$ LANGUAGE plpgsql;

-- FN-05 (Spec 1): listar_exames_criticos_atendimento
CREATE OR REPLACE FUNCTION listar_exames_criticos_atendimento(
    p_hadm_id INT,
    p_apenas_anormais BOOLEAN DEFAULT TRUE,
    p_limite INT DEFAULT 50
)
RETURNS TABLE (
    seq_exame INT,
    itemid INT,
    item_name VARCHAR,
    valuenum NUMERIC,
    valueuom VARCHAR,
    charttime TIMESTAMP,
    flag_anormal BOOLEAN
) AS $$
BEGIN
    RETURN QUERY
    SELECT e.seq_exame, e.itemid, c.item_name, e.valuenum, e.valueuom, e.charttime, e.flag_anormal
    FROM exame_clinico e
    JOIN catalogo_exame c ON c.itemid = e.itemid
    WHERE e.hadm_id = p_hadm_id
      AND (NOT p_apenas_anormais OR e.flag_anormal = TRUE)
    ORDER BY e.charttime DESC
    LIMIT LEAST(GREATEST(p_limite, 1), 100);
END;
$$ LANGUAGE plpgsql;

-- FN-06 (Spec 2): convocar_junta_deliberativa (mínimo 2 pareceres + R7)
CREATE OR REPLACE FUNCTION convocar_junta_deliberativa(
    p_hadm_id INT,
    p_agentes INT[],
    p_textos TEXT[],
    p_hipoteses VARCHAR[],
    p_riscos VARCHAR[],
    p_diretrizes INT[],
    p_indice_discordancia NUMERIC DEFAULT 0.00
)
RETURNS INT AS $$
DECLARE
    v_id_sessao INT;
    v_total INT;
    i INT;
BEGIN
    v_total := COALESCE(array_length(p_agentes, 1), 0);
    IF v_total < 2 THEN
        RAISE EXCEPTION 'Spec 2 / Regra R6 violada: mínimo de 2 pareceres obrigatórios.';
    END IF;

    INSERT INTO sessao_junta (hadm_id, indice_discordancia)
    VALUES (p_hadm_id, p_indice_discordancia)
    RETURNING id_sessao INTO v_id_sessao;

    FOR i IN 1..v_total LOOP
        INSERT INTO parecer_agente (id_sessao, num_parecer, id_agente, texto_parecer, hipotese_diagnostica, risco_detectado)
        VALUES (v_id_sessao, i, p_agentes[i], p_textos[i], p_hipoteses[i], p_riscos[i]);

        INSERT INTO fundamenta (id_sessao, num_parecer, id_diretriz)
        VALUES (v_id_sessao, i, p_diretrizes[i]);
    END LOOP;

    RETURN v_id_sessao;
END;
$$ LANGUAGE plpgsql;

-- FN-07 (Spec 3): prescrever_medicamento_com_alerta (FOR SHARE na creatinina e medicamento)
CREATE OR REPLACE FUNCTION prescrever_medicamento_com_alerta(
    p_hadm_id INT,
    p_num_registro VARCHAR,
    p_posologia VARCHAR
)
RETURNS TABLE (status_prescricao VARCHAR, alerta_renal BOOLEAN, mensagem_orientativa TEXT) AS $$
DECLARE
    v_risco VARCHAR;
    v_situacao VARCHAR;
    v_creatinina NUMERIC;
    v_alerta BOOLEAN := FALSE;
    v_msg TEXT := 'Prescrição liberada sem alerta renal.';
BEGIN
    PERFORM 1 FROM atendimento a WHERE a.hadm_id = p_hadm_id FOR SHARE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Atendimento % não encontrado.', p_hadm_id;
    END IF;

    SELECT m.categoria_risco_renal, m.situacao_registro
      INTO v_risco, v_situacao
      FROM medicamento m
     WHERE m.num_registro = p_num_registro
       FOR SHARE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Medicamento % não encontrado.', p_num_registro;
    END IF;
    IF v_situacao <> 'VALIDO' THEN
        RAISE EXCEPTION 'Regra R8 violada: medicamento % com situação %.', p_num_registro, v_situacao;
    END IF;

    SELECT e.valuenum
      INTO v_creatinina
      FROM exame_clinico e
     WHERE e.hadm_id = p_hadm_id AND e.itemid = 50912
     ORDER BY e.charttime DESC, e.seq_exame DESC
     LIMIT 1
       FOR SHARE;

    IF v_risco IN ('MODERADO', 'ALTO') AND COALESCE(v_creatinina, 0) > 1.5 THEN
        v_alerta := TRUE;
        v_msg := FORMAT('ALERTA RENAL: risco %s com creatinina %.2f mg/dL (> 1.5). Ajustar dose conforme CONITEC.', v_risco, v_creatinina);
    END IF;

    INSERT INTO prescreve (hadm_id, num_registro, data_prescricao, posologia, alerta_renal)
    VALUES (p_hadm_id, p_num_registro, CLOCK_TIMESTAMP(), p_posologia, v_alerta);

    RETURN QUERY SELECT 'GRAVADA'::VARCHAR, v_alerta, v_msg;
END;
$$ LANGUAGE plpgsql;

-- FN-08: consultar_deliberacoes_junta
CREATE OR REPLACE FUNCTION consultar_deliberacoes_junta(p_id_sessao INT)
RETURNS TABLE (
    id_sessao INT,
    data_hora_abertura TIMESTAMP,
    status_sessao VARCHAR,
    indice_discordancia NUMERIC,
    num_parecer INT,
    nome_agente VARCHAR,
    tipo_agente VARCHAR,
    hipotese_diagnostica VARCHAR,
    risco_detectado VARCHAR,
    texto_parecer TEXT,
    titulo_protocolo VARCHAR,
    url_protocolo VARCHAR
) AS $$
BEGIN
    RETURN QUERY
    SELECT s.id_sessao, s.data_hora_abertura, s.status_sessao, s.indice_discordancia,
           pa.num_parecer, ag.nome_agente, ag.tipo_agente,
           pa.hipotese_diagnostica, pa.risco_detectado, pa.texto_parecer,
           d.titulo_protocolo, d.url_protocolo
    FROM sessao_junta s
    JOIN parecer_agente pa ON pa.id_sessao = s.id_sessao
    JOIN agente_ia ag ON ag.id_agente = pa.id_agente
    JOIN fundamenta f ON f.id_sessao = pa.id_sessao AND f.num_parecer = pa.num_parecer
    JOIN diretriz_clinica d ON d.id_diretriz = f.id_diretriz
    WHERE s.id_sessao = p_id_sessao
    ORDER BY pa.num_parecer;
END;
$$ LANGUAGE plpgsql;

-- FN-09: buscar_diretrizes_clinicas_ativas
CREATE OR REPLACE FUNCTION buscar_diretrizes_clinicas_ativas(p_termo VARCHAR DEFAULT '')
RETURNS TABLE (id_diretriz INT, titulo_protocolo VARCHAR, url_protocolo VARCHAR) AS $$
BEGIN
    RETURN QUERY
    SELECT d.id_diretriz, d.titulo_protocolo, d.url_protocolo
    FROM diretriz_clinica d
    WHERE d.titulo_protocolo ILIKE '%' || COALESCE(p_termo, '') || '%'
    ORDER BY d.id_diretriz;
END;
$$ LANGUAGE plpgsql;

-- FN-10: calcular_escore_gravidade_sofa (determinístico por órgãos e marcadores)
CREATE OR REPLACE FUNCTION calcular_escore_gravidade_sofa(p_hadm_id INT)
RETURNS INT AS $$
DECLARE
    v_creatinina NUMERIC;
    v_plaquetas NUMERIC;
    v_bilirrubina NUMERIC;
    v_lactato NUMERIC;
    v_leucocitos NUMERIC;
    v_renal INT := 0;
    v_coag INT := 0;
    v_hep INT := 0;
    v_lact INT := 0;
    v_leuc INT := 0;
    v_sofa INT := 0;
BEGIN
    PERFORM 1 FROM atendimento a WHERE a.hadm_id = p_hadm_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Atendimento % não encontrado.', p_hadm_id;
    END IF;

    SELECT valuenum INTO v_creatinina FROM exame_clinico
     WHERE hadm_id = p_hadm_id AND itemid = 50912 AND valuenum IS NOT NULL
     ORDER BY charttime DESC, seq_exame DESC LIMIT 1;

    SELECT valuenum INTO v_plaquetas FROM exame_clinico
     WHERE hadm_id = p_hadm_id AND itemid = 51265 AND valuenum IS NOT NULL
     ORDER BY charttime DESC, seq_exame DESC LIMIT 1;

    SELECT valuenum INTO v_bilirrubina FROM exame_clinico
     WHERE hadm_id = p_hadm_id AND itemid = 50885 AND valuenum IS NOT NULL
     ORDER BY charttime DESC, seq_exame DESC LIMIT 1;

    SELECT valuenum INTO v_lactato FROM exame_clinico
     WHERE hadm_id = p_hadm_id AND itemid = 50813 AND valuenum IS NOT NULL
     ORDER BY charttime DESC, seq_exame DESC LIMIT 1;

    SELECT valuenum INTO v_leucocitos FROM exame_clinico
     WHERE hadm_id = p_hadm_id AND itemid = 51301 AND valuenum IS NOT NULL
     ORDER BY charttime DESC, seq_exame DESC LIMIT 1;

    IF v_creatinina IS NOT NULL THEN
        v_renal := CASE
            WHEN v_creatinina >= 5.0 THEN 4
            WHEN v_creatinina >= 3.5 THEN 3
            WHEN v_creatinina >= 2.0 THEN 2
            WHEN v_creatinina >= 1.2 THEN 1
            ELSE 0
        END;
    END IF;

    IF v_plaquetas IS NOT NULL THEN
        v_coag := CASE
            WHEN v_plaquetas < 20.0 THEN 4
            WHEN v_plaquetas < 50.0 THEN 3
            WHEN v_plaquetas < 100.0 THEN 2
            WHEN v_plaquetas < 150.0 THEN 1
            ELSE 0
        END;
    END IF;

    IF v_bilirrubina IS NOT NULL THEN
        v_hep := CASE
            WHEN v_bilirrubina >= 12.0 THEN 4
            WHEN v_bilirrubina >= 6.0 THEN 3
            WHEN v_bilirrubina >= 2.0 THEN 2
            WHEN v_bilirrubina >= 1.2 THEN 1
            ELSE 0
        END;
    END IF;

    IF v_lactato IS NOT NULL THEN
        v_lact := CASE
            WHEN v_lactato > 4.0 THEN 4
            WHEN v_lactato > 2.0 THEN 2
            ELSE 0
        END;
    END IF;

    IF v_leucocitos IS NOT NULL THEN
        v_leuc := CASE
            WHEN v_leucocitos < 2.0 OR v_leucocitos > 20.0 THEN 2
            WHEN v_leucocitos < 4.0 OR v_leucocitos > 11.0 THEN 1
            ELSE 0
        END;
    END IF;

    v_sofa := LEAST(24, v_renal + v_coag + v_hep + v_lact + v_leuc);
    UPDATE atendimento SET escore_sofa = v_sofa WHERE hadm_id = p_hadm_id;
    RETURN v_sofa;
END;
$$ LANGUAGE plpgsql;
