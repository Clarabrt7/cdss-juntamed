-- =============================================================================
-- 05_seed_inicial.sql
-- Dados Iniciais de Governança Clínica (CONITEC/SUS, Agentes IA e Catálogo Base)
-- =============================================================================

TRUNCATE TABLE fundamenta, parecer_agente, diretriz_clinica, agente_ia, catalogo_exame RESTART IDENTITY CASCADE;

-- 1. DIRETRIZ_CLINICA: Protocolos oficiais do Ministério da Saúde / CONITEC
INSERT INTO diretriz_clinica (titulo_protocolo, url_protocolo) VALUES
    ('PCDT Sepse e Choque Séptico em Adultos - CONITEC/MS', 'https://www.gov.br/conitec/pt-br/midias/protocolos/pcdt-sepse'),
    ('PCDT Injúria Renal Aguda e Ajuste de Antimicrobianos - CONITEC/MS', 'https://www.gov.br/conitec/pt-br/midias/protocolos/pcdt-ira'),
    ('Diretriz Brasileira de Terapia Intensiva e Monitoramento SOFA - AMIB/MS', 'https://www.amib.org.br/diretrizes-sofa'),
    ('Protocolo de Segurança na Prescrição, Uso e Administração de Medicamentos - ANVISA/MS', 'https://www.gov.br/anvisa/pt-br/seguranca-paciente'),
    ('PCDT Insuficiência Respiratória Aguda e Ventilação Mecânica - CONITEC/MS', 'https://www.gov.br/conitec/pt-br/midias/protocolos/pcdt-ira-vm');

-- 2. AGENTE_IA: Agentes especialistas da Junta Deliberativa
INSERT INTO agente_ia (nome_agente, tipo_agente) VALUES
    ('Agente Sentinela SOFA', 'Risco Clínico e Triagem (SOFA)'),
    ('Agente Red-Team Clínico', 'Diagnóstico Diferencial / Advogado do Diabo'),
    ('Agente Farmacovigilância Renal', 'Auditoria Renal e Farmacovigilância'),
    ('Agente Auditor CONITEC', 'Conformidade de Protocolos CONITEC/SUS');

-- 3. CATALOGO_EXAME: Marcadores laboratoriais críticos base (MIMIC-IV)
INSERT INTO catalogo_exame (itemid, item_name, valueuom_padrao) VALUES
    (50912, 'Creatinine', 'mg/dL'),
    (50813, 'Lactate', 'mmol/L'),
    (51265, 'Platelet Count', 'K/uL'),
    (50885, 'Bilirubin, Total', 'mg/dL'),
    (51301, 'White Blood Cells', 'K/uL');
