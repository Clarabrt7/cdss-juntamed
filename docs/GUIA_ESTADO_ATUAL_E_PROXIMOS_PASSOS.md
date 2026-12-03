# Guia de Estado Atual e Próximos Passos — CDSS-JuntaMed

> **Objetivo deste documento:** Consolidar a análise completa da documentação das entregas (`Entrega 1 e 2 ja feitas - Banco de Dados.pdf` e `entrega_3.pdf`), do plano no Kanban (`docs/KANBAN_PLANO_MVP.md`) e do estado real dos arquivos no repositório (branch `init`), servindo como guia de referência para os próximos passos de implementação.
> **Data da análise:** 03/12/2026

---

## 1. Síntese da Documentação das Entregas

### 1.1. O que já foi definido nas Entregas 1 e 2 (`docs/Entrega 1 e 2 ja feitas - Banco de Dados.pdf`)
- **Problema / Dor Real:** Combate ao *viés de ancoragem* e à sobrecarga cognitiva de médicos em emergência/UTI ao cruzar exames, diretrizes CONITEC/SUS e prescrições nefrotóxicas.
- **Fontes Públicas:**
  1. **OpenDataSUS / CNES** (`https://apidadosabertos.saude.gov.br/cnes`, API REST / CSV) — estabelecimentos e corpo clínico.
  2. **ANVISA** (`dados.gov.br`, CSV `;`, UTF-8/ISO-8859-1) — catálogo de medicamentos e situação de registro.
  3. **PhysioNet MIMIC-IV Clinical Database Demo v2.2** (`patients.csv`, `admissions.csv`, `labevents.csv`) — 100 pacientes, ~250 internações e exames laboratoriais (ex.: Creatinina `50912`, Lactato `50813`).
- **Modelo Conceitual (ERD Chen) & Regras de Negócio (R1–R8):**
  - **13 estruturas principais:** 8 entidades fortes (`UNIDADE_SAUDE`, `MEDICO`, `PACIENTE`, `ATENDIMENTO`, `SESSAO_JUNTA`, `AGENTE_IA`, `DIRETRIZ_CLINICA`, `MEDICAMENTO`), 2 entidades fracas (`EXAME_CLINICO`, `PARECER_AGENTE`) e 3 relacionamentos N:M (`LOTA`, `FUNDAMENTA`, `PRESCREVE`).
  - **R1:** Médico $\leftrightarrow$ Unidade (N:M, participação total-total via `LOTA`).
  - **R2 / R3:** `ATENDIMENTO` exige exatamente 1 `PACIENTE` e 1 `MEDICO` responsável.
  - **R4:** `EXAME_CLINICO` é entidade fraca identificada por `(hadm_id, seq_exame)`.
  - **R5 / R6 / R7:** `SESSAO_JUNTA` vinculada a `ATENDIMENTO`; `PARECER_AGENTE` é entidade fraca `(id_sessao, num_parecer)` emitida por `AGENTE_IA` e obrigatoriamente fundamentada por $\ge 1$ `DIRETRIZ_CLINICA` (`FUNDAMENTA`).
  - **R8:** `PRESCREVE` registra `posologia` e `alerta_renal` (cruzando medicamento nefrotóxico + creatinina sérica).
- **Catálogo de Funções (FN-01 a FN-10):**
  - **Leitura:** `FN-01` (`autenticar_e_consultar_corpo_clinico`), `FN-03` (`consultar_historico_paciente`), `FN-05` (`listar_exames_criticos_atendimento` — **Spec 1**), `FN-08` (`consultar_deliberacoes_junta`), `FN-09` (`buscar_diretrizes_clinicas_ativas`).
  - **Gravação / Transacionais:** `FN-02` (`abrir_atendimento_clinico`), `FN-04` (`registrar_resultado_exame` — `FOR UPDATE`), `FN-06` (`convocar_junta_deliberativa` — **Spec 2**, $\ge 2$ pareceres, rollback total), `FN-07` (`prescrever_medicamento_com_alerta` — **Spec 3**, `FOR SHARE`, creatinina > 1.5 mg/dL), `FN-10` (`calcular_escore_gravidade_sofa`).
- **Ingestão / ETL (Item 05):** Arquitetura em duplo estágio (`STG_*` $\rightarrow$ Produção em transação ACID única), tratamento de duplicidades (`ON CONFLICT` e `ROW_NUMBER()`), campos nulos (`UNID_NAO_INFORMADA`, `razao_social`), detecção de encoding/delimitador, coerção decimal (`"1,5"` $\rightarrow$ `1.5`) e tabela de rejeição auditada.

### 1.2. Requisitos da Entrega 3 (`docs/entrega_3.pdf`)
- **Artefatos finais:**
  1. **Relatório final em PDF** (Capa + Premissas + Etapas 1 a 3 revisadas com **Histórico de alterações** + Etapa 4: Itens 11, 12 e 13, com ERD, catálogo, specs e DDL legíveis *dentro* do PDF).
  2. **Arquivo `.zip` do código:** aplicação, DDL/script de criação do banco, script de carga e **`LEIAME`** para execução em **máquina limpa** (sem embutir a base pública inteira).
  3. **Slides em PDF** para apresentação de **10 minutos** (roteiro Item 03a + demonstração ao vivo rodando sobre dados públicos carregados + perguntas para ambos os integrantes).
- **Critérios de Correção:**
  - **Justificativa:** Toda decisão explica o porquê e como foi gerada.
  - **Rastreabilidade:** Regras, ERD, funções, esquema lógico/físico e código contam exatamente a mesma história.
  - **Item 12(a) — Relacional:** Mapear 1:N, N:M, entidade fraca, atributo multivalorado, **demonstrar 3FN** e apresentar DDL completo + índices (Item 12c).
  - **Item 13(b) e 13(c):** Exemplos reais de execução das funções principais + registro explícito de **diferenças entre o especificado (Etapas 1–3) e o implementado** com o motivo de cada mudança.

---

## 2. Inventário Real do Repositório (Estado Atual na Branch `init`)

### 2.1. O que JÁ está feito no repositório
| Arquivo | Conteúdo / Estado atual | Observações |
| :--- | :--- | :--- |
| [README.md](file:///home/alomy/Projetos/cdss-juntamed/README.md) | Visão geral, lista de fontes públicas e ordem de execução | Cita pastas `etl/`, `data/` e `specs/` que ainda não existem no repo |
| [requirements.txt](file:///home/alomy/Projetos/cdss-juntamed/requirements.txt) | `psycopg[binary]`, `pandas`, `requests`, `python-dotenv`, `pyyaml`, `chardet` | Falta `pytest` (previsto na `ISS-05` do Kanban) |
| [.env.example](file:///home/alomy/Projetos/cdss-juntamed/.env.example) | Variáveis `DB_*`, `CNES_API_URL`, `ANVISA_CSV_PATH`, `MIMIC_DIR_PATH` | Pronto para uso |
| [.gitignore](file:///home/alomy/Projetos/cdss-juntamed/.gitignore) | Ignora `.venv`, `.env`, `data/raw/*`, `data/processed/*`, logs | Alinhado com a regra de não versionar bases brutas no `.zip` |
| [sql/01_ddl_tabelas.sql](file:///home/alomy/Projetos/cdss-juntamed/sql/01_ddl_tabelas.sql) | DDL das 13 tabelas principais | Possui lacunas de colunas/3FN e `CHECK`s no SQL (detalhado na Seção 3) |
| [sql/02_indices.sql](file:///home/alomy/Projetos/cdss-juntamed/sql/02_indices.sql) | 7 índices (`idx_exame_clinico_criticos` B-Tree + índices em FKs e `medicamento`) | Numeração atual é `02_`, diferente de `03_indices.sql` citada nos docs |
| [sql/03_seed_inicial.sql](file:///home/alomy/Projetos/cdss-juntamed/sql/03_seed_inicial.sql) | Seed de 5 diretrizes `CONITEC/MS` e 4 registros em `agente_ia` | Numeração atual é `03_`, diferente de `05_seed_inicial.sql` citada nos docs |
| [docs/documenta_o_de_configura_o_cdss_juntamed.md](file:///home/alomy/Projetos/cdss-juntamed/docs/documenta_o_de_configura_o_cdss_juntamed.md) | Roteiro de instalação PostgreSQL local / Docker | Referencia `sql/01`..`05` e `etl_audit_log` |
| [docs/KANBAN_PLANO_MVP.md](file:///home/alomy/Projetos/cdss-juntamed/docs/KANBAN_PLANO_MVP.md) | Plano completo Clean Architecture + 29 issues (`ISS-01` a `ISS-29`) | Nenhuma subtask marcada como concluída (`[ ]`) |

### 2.2. O que AINDA NÃO existe no repositório
- **Scripts SQL faltantes:**
  - `sql/02_ddl_staging_auditoria.sql` (6 tabelas `stg_*` + `etl_audit_log`).
  - `sql/04_funcoes_transacoes.sql` (funções SQL/PLpgSQL ou queries de suporte e trigger `DEFERRABLE` se aplicável).
- **Especificações YAML (`specs/`):** `spec_01_listar_exames_criticos.yaml`, `spec_02_convocar_junta_deliberativa.yaml`, `spec_03_prescrever_medicamento_com_alerta.yaml` (estão apenas no PDF da Entrega 2).
- **Aplicação Python (`src/cdss_juntamed/` e `main.py`):**
  - Camadas `domain/`, `application/`, `infrastructure/` (DB, UoW, Repositórios, ETL Extractors, Motor da Junta) e `presentation/cli/`.
- **Testes (`tests/unit/` e `tests/integration/`):** Nenhum teste implementado.
- **Documentação de entrega final:** `LEIAME.md` (máquina limpa), evidências de execução (Item 13b/13c), atualização do relatório PDF e slides.

---

## 3. Diagnóstico Técnico: Lacunas e Divergências a Resolver

Antes ou durante a implementação em Python, há **5 pontos críticos** mapeados entre `sql/01_ddl_tabelas.sql`, `Entrega 2` e `KANBAN_PLANO_MVP.md`:

1. **Normalização 1FN / 3FN (`ISS-01`):**
   - `paciente.alergias TEXT[]` em `sql/01_ddl_tabelas.sql` fere a atomicidade da **1FN**. Recomendação do Kanban: normalizar para tabela `paciente_alergia(subject_id, alergia)` e validar atomicidade no backend.
   - `exame_clinico(itemid, item_name)` gera dependência transitiva `itemid -> item_name` (**3FN**). Decisão pendente: extrair `catalogo_exame(itemid PK, item_name, valueuom_padrao)` ou justificar formalmente a desnormalização para Spec 1 + garantir consistência no backend.
2. **Atributos da Entrega 2 ausentes em `sql/01_ddl_tabelas.sql` (`ISS-01`):**
   - `unidade_saude`: `codigo_municipio` (FN-01)
   - `medico`: `especialidade` (FN-01)
   - `paciente`: `genero` (FN-03)
   - `atendimento`: `co_cnes`, `dischtime`, `motivo_admissao` (FN-02, FN-03)
   - `sessao_junta`: `data_hora_abertura`, `status_sessao` (FN-08)
   - `agente_ia`: `nome_agente` (FN-08)
   - `parecer_agente`: `hipotese_diagnostica`, `risco_detectado` (FN-08, Spec 2)
   - `diretriz_clinica`: `url_protocolo` (FN-08)
3. **Fronteira de `CHECK`s: SQL vs. Backend Python (`ISS-02`):**
   - `sql/01_ddl_tabelas.sql` ainda mantém `CHECK`s (`idade`, `escore_sofa`, `seq_exame`, `indice_discordancia`, `num_parecer`).
   - Diretriz do Kanban: centralizar validações de domínio, formas normais e regras R1–R8 na camada `domain/` em Python, mantendo no PostgreSQL PKs, FKs, `NOT NULL`, `UNIQUE` e locks (`FOR UPDATE` / `FOR SHARE`).
4. **Numeração dos arquivos em `sql/` e tabela de auditoria (`ISS-02` / `ISS-04`):**
   - Hoje existem `01_ddl_tabelas.sql`, `02_indices.sql` e `03_seed_inicial.sql`. Ao adicionar staging/auditoria e funções, padronizar para a sequência `01`..`05` descrita no `README.md` e no guia de configuração.
   - Padronizar o nome `etl_audit_log` (citado no `README.md` e Kanban) em vez de `carga_rejeitada_log` (citado na Entrega 2 p. 20), documentando no Item 13(c).
5. **Alinhamento de Regras das Specs (`ISS-03`):**
   - `Spec 2` (`FN-06`): mínimo **2 pareceres**, cada um com `id_agente` e $\ge 1$ `id_diretriz`, cálculo de `indice_discordancia` e alerta de viés (> 60%).
   - `Spec 3` (`FN-07`): `FOR SHARE` na última creatinina (`valuenum > 1.5 mg/dL`) + validação `situacao_registro == 'VALIDO'` + retorno com `status_prescricao`, `alerta_renal` e `mensagem_orientativa`.

---

## 4. Mapa de Progresso do Kanban (`docs/KANBAN_PLANO_MVP.md`)

| Épico | Issues | Status Atual | O que falta fazer |
| :--- | :--- | :--- | :--- |
| **1. Governança de Dados e SQL** | `ISS-01` a `ISS-04` | **Parcial** (`01_ddl`, `indices` e `seed` iniciais criados) | Fechar DDL com 1FN/3FN + colunas faltantes, criar `02_ddl_staging_auditoria.sql`, alinhar numeração `01..05` e validar execução limpa no Postgres |
| **2. Clean Architecture e Domain** | `ISS-05` a `ISS-10` | **Não iniciado** | Criar `src/cdss_juntamed/domain/`, exceções, Value Objects, entidades, checks de normalização, políticas R1–R8, serviços (SOFA, Discordância, Renal) e portas |
| **3. Infraestrutura PostgreSQL** | `ISS-11` a `ISS-14` | **Não iniciado** | `Settings` (`.env`), `PostgresUnitOfWork` (`psycopg3`), repositórios parametrizados com `FOR UPDATE` e `FOR SHARE` |
| **4. Pipeline ETL Duplo Estágio** | `ISS-15` a `ISS-19` | **Não iniciado** | Extractors CNES, ANVISA e MIMIC-IV Demo + `LoadStagingUseCase` (`etl_audit_log`) + `MergeProductionUseCase` (`ON CONFLICT` / `ROW_NUMBER()`) |
| **5. Use Cases, Junta, CLI e Testes** | `ISS-20` a `ISS-25` | **Não iniciado** | Use cases `FN-01`..`FN-10`, motor local `AgenteJuntaProvider`, CLI (`main.py`), `tests/unit/` e `tests/integration/` |
| **6. Documentação e Entrega** | `ISS-26` a `ISS-28` (+ `ISS-29` Bônus) | **Não iniciado** | `LEIAME.md` (máquina limpa), atualização `README.md`, consolidação Etapa 4 no PDF (Itens 11–13), slides (10 min) e `.zip` |

---

## 5. Roteiro de Execução Guiada (Próximos Passos)

Ordem recomendada para destravar o projeto sem retrabalho:
1. **Passo 1 — Fechar Contrato SQL & Normalização (`ISS-01` a `ISS-04`):**
   - Revisar `sql/01_ddl_tabelas.sql` (1FN `paciente_alergia`, 3FN `catalogo_exame` ou justificativa, colunas faltantes da Entrega 2 e definição dos `CHECK`s).
   - Criar `sql/02_ddl_staging_auditoria.sql`, renomear `02_indices.sql` $\rightarrow$ `03_indices.sql` e `03_seed_inicial.sql` $\rightarrow$ `05_seed_inicial.sql` (e criar `04_funcoes_transacoes.sql` se mantido no banco), testando execução limpa no PostgreSQL.
2. **Passo 2 — Fundação Python + Camada `domain/` (`ISS-05` a `ISS-10` + `ISS-24`):**
   - Montar estrutura Clean Architecture (`src/cdss_juntamed/`), adicionar `pytest` ao `requirements.txt` e implementar VOs, Entidades, Checks 1FN/3FN/R1–R8 e Domain Services com testes unitários passando sem banco.
3. **Passo 3 — Infraestrutura DB + ETL (`ISS-11` a `ISS-19`):**
   - Implementar `PostgresUnitOfWork`, Repositórios (`FOR UPDATE` / `FOR SHARE`), Extractors (CNES, ANVISA, MIMIC-IV Demo) e carga em 2 estágios (`stg_*` + `etl_audit_log` $\rightarrow$ produção).
4. **Passo 4 — Use Cases Clínicos, Motor da Junta e CLI (`ISS-20` a `ISS-23` + `ISS-25`):**
   - Implementar `FN-01`..`FN-10`, `MotorJuntaClinicaLocal`, `main.py` (`demo run` e subcomandos) e suíte `tests/integration/` validando índice, rollback e concorrência.
5. **Passo 5 — Empacotamento e Entrega Acadêmica (`ISS-26` a `ISS-28`):**
   - Escrever `LEIAME.md`, validar em ambiente limpo, gerar `.zip` sem bases brutas, consolidar Relatório PDF (Itens 11, 12, 13b, 13c e Histórico) e Slides.
