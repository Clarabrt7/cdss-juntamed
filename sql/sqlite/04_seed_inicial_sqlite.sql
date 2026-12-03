-- =============================================================================
-- 04_seed_inicial_sqlite.sql
-- Dados Iniciais de Governança Clínica (CONITEC/SUS, Agentes IA e Catálogo Base)
-- =============================================================================

DELETE FROM fundamenta;
DELETE FROM parecer_agente;
DELETE FROM diretriz_clinica;
DELETE FROM agente_ia;
DELETE FROM catalogo_exame;
DELETE FROM sqlite_sequence WHERE name IN ('diretriz_clinica', 'agente_ia', 'sessao_junta');

INSERT INTO diretriz_clinica (titulo_protocolo, url_protocolo) VALUES
    ('PCDT Sepse e Choque Séptico em Adultos - CONITEC/MS', 'https://www.gov.br/conitec/pt-br/midias/protocolos/pcdt-sepse'),
    ('PCDT Injúria Renal Aguda e Ajuste de Antimicrobianos - CONITEC/MS', 'https://www.gov.br/conitec/pt-br/midias/protocolos/pcdt-ira'),
    ('Diretriz Brasileira de Terapia Intensiva e Monitoramento SOFA - AMIB/MS', 'https://www.amib.org.br/diretrizes-sofa'),
    ('Protocolo de Segurança na Prescrição, Uso e Administração de Medicamentos - ANVISA/MS', 'https://www.gov.br/anvisa/pt-br/seguranca-paciente'),
    ('PCDT Insuficiência Respiratória Aguda e Ventilação Mecânica - CONITEC/MS', 'https://www.gov.br/conitec/pt-br/midias/protocolos/pcdt-ira-vm');

INSERT INTO agente_ia (nome_agente, tipo_agente) VALUES
    ('Agente Sentinela SOFA', 'Risco Clínico e Triagem (SOFA)'),
    ('Agente Red-Team Clínico', 'Diagnóstico Diferencial / Advogado do Diabo'),
    ('Agente Farmacovigilância Renal', 'Auditoria Renal e Farmacovigilância'),
    ('Agente Auditor CONITEC', 'Conformidade de Protocolos CONITEC/SUS');

INSERT INTO catalogo_exame (itemid, item_name, valueuom_padrao) VALUES
    (50912, 'Creatinine', 'mg/dL'),
    (50813, 'Lactate', 'mmol/L'),
    (51265, 'Platelet Count', 'K/uL'),
    (50885, 'Bilirubin, Total', 'mg/dL'),
    (51301, 'White Blood Cells', 'K/uL');
