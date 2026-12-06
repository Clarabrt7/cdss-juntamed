# Roadmap, Épicos, Issues e Tasks — CDSS-JuntaMed

Documento consolidado com tudo o que falta no repositório **CDSS-JuntaMed** para sair do MVP atual até o **estado final e primoroso** — cobrindo engenharia de software (backend Clean Architecture, ETL com staging, Junta Multiagente com IA, FastAPI, persistência exclusiva em PostgreSQL 16 via Docker, frontend clínico React/TS, testes e CI) e os requisitos da **Entrega 3 (`docs/entrega_3.pdf`)**.

---

## 1. Diagnóstico do Estado Atual (Baseado no Repositório)

| Camada / Área | O que já existe hoje | Lacunas identificadas |
| :--- | :--- | :--- |
| **SQL / DDL (`sql/`)** | DDL 3FN (`unidade_saude`, `medico`, `lota`, `paciente`, `paciente_alergia`, `atendimento`, `catalogo_exame`, `exame_clinico`, `sessao_junta`, `agente_ia`, `parecer_agente`, `diretriz_clinica`, `fundamenta`, `medicamento`, `prescreve`), staging `stg_*`, `etl_audit_log`, índices, funções PL/pgSQL (`FN-01`..`FN-10`), trigger `DEFERRABLE` `R7` e Docker (`Dockerfile.postgres` + `docker-compose.yml`). | `FN-10` no SQL usa fórmula simplificada (`LEAST(24, v_anormais * 2)`); tabelas clínicas (`atendimento`, `exame_clinico`, `medicamento`, `medico`, `lota`, `paciente`) aguardam carga das fontes públicas via ETL/staging. |
| **Domain (`src/cdss_juntamed/domain/`)** | Exceções (`DomainError`, `ValidationError`, `NotFoundError`, `BusinessRuleError`, `ConflictError`) e os contratos `BancoPort`, `FonteWebPort`, `ModeloIAPort` atualizados para `FN-01`..`FN-10`. | Faltam Entidades, Value Objects, validações de domínio (`idade 0..130`, `CRM`, `co_cnes`, `num_registro`, `escore_sofa 0..24`), exceções especializadas em `domain/exceptions.py` com código da regra `R1–R8` e tipagem de `BancoPort` sem `dict`s crus. |
| **Application (`src/cdss_juntamed/application/`)** | Casos de uso base para `FN-01`..`FN-10`, listagens clínicas, validação de junta e auditoria ETL (`use_cases.py`). | Faltam DTOs tipados (`dtos.py`), atomicidade única em `PrescreverComAlertaUseCase` (`FN-07`), cálculo determinístico do escore SOFA (`FN-10`), persistência/cálculo de discordância (`> 60%`) em `ConvocarJuntaUseCase` (`FN-06`) e enforcement completo das regras `R1–R8`. |
| **Services / ETL (`src/cdss_juntamed/services/`)** | `PostgresBancoService` (implementando `BancoPort` exclusivamente via PostgreSQL / `psycopg`), `CnesWebService` (apenas estabelecimentos, sem staging), `ModeloIAServiceStub` (lança `NotImplementedError`). | Faltam: ETL via `stg_*` + `etl_audit_log`, carga de corpo clínico CNES (`medico`/`lota`), ETL ANVISA, ETL MIMIC-IV Demo, script `scripts/carregar_dados.py`, integração Groq Free + fallback determinístico e atomicidade única `FOR SHARE` em `FN-07`. |
| **Controller / API (`src/cdss_juntamed/controller/`)** | `CdssController`, schemas Pydantic v2 (`schemas.py`) e aplicação **FastAPI** (`http_api.py` + `uvicorn`, Swagger `/docs` e handlers globais de erro). | Falta endpoint `POST /api/etl/carregar` (após Épico 2) e preservar o tipo exato de `DomainError` em `CdssController.listar_exames_criticos` e `CdssController.prescrever`. |
| **Frontend (`frontend/src/`)** | `App.tsx`, `ArchitectureDiagram.tsx`, `apiClient.ts` e `types/api.ts` com formulário básico de teste apontando para PostgreSQL. | Interface ainda exibe `JSON.stringify` bruto, `hadm_id` fixo, botão stub da Junta, sem fluxo clínico de seleção de atendimento, sem badge SOFA, sem cards de pareceres/discordância/CONITEC, sem visualização de alergias/prescrições/auditoria ETL. |
| **Testes, Qualidade e CI** | Nenhum arquivo de teste (`tests/` inexistente), sem CI. | Faltam testes unitários e de integração PostgreSQL (`pytest`), lint/type-check (`ruff`, `mypy`) e pipeline automatizado. |
| **Entrega 3 (`docs/entrega_3.pdf`)** | `docs/Entrega 1 e 2 ja feitas - Banco de Dados.pdf` (Etapas 1–3). | Faltam: correções e histórico no PDF das Etapas 1–3, Diagrama Chen legível no PDF, Etapa 4 (Itens 11–13), `LEIAME.md` validado em máquina limpa, `.zip` limpo com script de carga e slides PDF (10 min). |

---

## 2. Mapa de Execução por Fases

```mermaid
flowchart LR
    F1["Fase 1: Domínio, DTOs e Regras R1-R8"] --> F2["Fase 2: ETL Staging + Dados Públicos"]
    F2 --> F3["Fase 3: Catálogo FN-01..FN-10 + Transações"]
    F3 --> F4["Fase 4: Junta IA (Groq + Fallback)"]
    F4 --> F5["Fase 5: FastAPI + Postgres/Docker"]
    F5 --> F6["Fase 6: Frontend Clínico Primoroso"]
    F6 --> F7["Fase 7: Testes, CI e Qualidade"]
    F7 --> F8["Fase 8: Entrega 3 (PDF, LEIAME, .zip, Slides)"]
```

---

## 3. Épicos, Issues e Tasks

### ÉPICO 1 — Domínio, Tipagem e Regras de Negócio (`R1–R8`)

#### `ISS-01` — Criar Entidades, Value Objects e DTOs tipados em `domain/` e `application/`
- **Prioridade:** `P0 - Crítico` | **Labels:** `backend`, `architecture`, `domain`
- **Dependências:** Nenhuma
- **Contexto:** Hoje `src/cdss_juntamed/domain/ports.py` e `src/cdss_juntamed/application/use_cases.py` trafegam apenas `dict`s genéricos, sem validação centralizada de domínio (comentada inclusive em `sql/01_ddl_tabelas.sql`).
- **Tasks:**
  - [ ] Criar `src/cdss_juntamed/domain/entities.py` com dataclasses/modelos tipados para `UnidadeSaude`, `Medico`, `Paciente`, `Atendimento`, `ExameClinico`, `SessaoJunta`, `ParecerAgente`, `DiretrizClinica`, `Medicamento` e `Prescricao`.
  - [ ] Criar `src/cdss_juntamed/domain/value_objects.py` validando invariantes de domínio:
    - [ ] `co_cnes` (6 a 7 dígitos numéricos válidos), `crm` (4 a 10 caracteres alfanuméricos/dígitos), `num_registro` ANVISA (13 dígitos/caracteres padronizados).
    - [ ] `idade` (`0 <= idade <= 130`), `motivo_admissao` (5 a 500 caracteres), `escore_sofa` (0 a 24).
    - [ ] Enums para `CategoriaRiscoRenal` (`BAIXO`, `MODERADO`, `ALTO`), `SituacaoRegistro` (`VALIDO`, `INATIVO`, `CANCELADO`), `RiscoDetectado` (`BAIXO`, `MODERADO`, `ALTO`, `CRITICO`) e `StatusSessao` (`EM_ANALISE`, `CONCLUIDA`, `VALIDADA_MEDICO`, `REQUER_REVISAO`).
  - [ ] Criar `src/cdss_juntamed/application/dtos.py` com DTOs de entrada e saída para todas as funções `FN-01` a `FN-10`.
  - [ ] Atualizar `BancoPort`, `FonteWebPort` e `ModeloIAPort` em `src/cdss_juntamed/domain/ports.py` para usar os tipos e DTOs definidos.
- **Critérios de Aceite:**
  - Nenhum caso de uso em `application/` manipula chaves mágicas de `dict` sem validação prévia.
  - Valores inválidos de domínio (ex.: `idade = -1`, `escore_sofa = 30`, `motivo_admissao` curto) falham imediatamente na camada de domínio antes de tocar o banco.

#### `ISS-02` — Enforçar Regras `R1–R8` e especializar exceções de domínio
- **Prioridade:** `P0 - Crítico` | **Labels:** `backend`, `domain`, `business-rules`
- **Dependências:** `ISS-01`
- **Contexto:** Atualmente apenas `R8` e checagens pontuais em `PostgresBancoService`/`UseCases` estão presentes; erros em `listar_exames_criticos` e `prescrever` ainda são capturados no `CdssController` como `{"ok": False, "erro": ...}`.
- **Tasks:**
  - [ ] Consolidar exceções especializadas em `src/cdss_juntamed/domain/exceptions.py` carregando código explícito da regra (`R1`..`R8`), mantendo compatibilidade com `ValidationError`, `NotFoundError`, `BusinessRuleError` e `ConflictError`.
  - [ ] Implementar verificações explícitas no domínio/aplicação para:
    - [ ] **R1:** médico e unidade vinculados em `lota` antes de abrir atendimento (`FN-02`).
    - [ ] **R2 / R3:** existência de `paciente` e `medico` no `ATENDIMENTO`.
    - [ ] **R4:** existência de `atendimento` para registrar exame e sequência parcial `seq_exame` por episódio.
    - [ ] **R5 / R6:** sessão vinculada a atendimento existente, mínimo de 2 pareceres e autoria obrigatória de `agente_ia`.
    - [ ] **R7:** todo parecer vinculado a pelo menos 1 `diretriz_clinica` válida.
    - [ ] **R8:** medicamento `VALIDO` e cálculo obrigatório de `alerta_renal`.
  - [ ] Atualizar `CdssController` para preservar o tipo/código da exceção para a camada HTTP.
- **Critérios de Aceite:**
  - Nenhuma violação de `R1–R8` produz erro 500 ou traceback de banco para o cliente.
  - Toda recusa de regra retorna mensagem clara indicando a regra violada (`R1`..`R8`).

---

### ÉPICO 2 — Ingestão de Dados Públicos, Staging (`stg_*`) e Auditoria ETL

#### `ISS-03` — Evoluir `CnesWebService` para passar por `stg_*`, `etl_audit_log` e carregar corpo clínico (`medico` + `lota`)
- **Prioridade:** `P0 - Crítico` | **Labels:** `etl`, `cnes`, `staging`
- **Dependências:** `ISS-01`
- **Contexto:** `CnesWebService` busca apenas `estabelecimentos` (limite 10) e `SincronizarCnesUseCase` descarta rejeitados em memória sem gravar em `stg_unidade_saude` nem em `etl_audit_log`. Além disso, `medico` e `lota` estão vazios no banco, impossibilitando testar `FN-01` e `FN-02` (`R1`).
- **Tasks:**
  - [ ] Atualizar o fluxo de sincronização CNES para primeiro gravar os dados brutos em `stg_unidade_saude`, `stg_medico` e `stg_lota`.
  - [ ] Validar campos obrigatórios (`co_cnes`, `no_fantasia` com fallback para `nome_razao_social`, `crm`, `nome_medico`) e persistir registros rejeitados em `etl_audit_log` com `fonte = 'CNES'` e motivo explícito.
  - [ ] Consumir endpoint de profissionais/corpo clínico do OpenDataSUS/CNES por estabelecimento (com tratamento de paginação, timeout, retry e fallback estruturado caso o endpoint público de profissionais esteja indisponível/vazio para o CNES retornado, mantendo vínculo real `R1` em `lota`).
  - [ ] Executar promoção da staging para `unidade_saude`, `medico` e `lota` via `INSERT ... ON CONFLICT DO UPDATE` em transação única.
- **Critérios de Aceite:**
  - Após rodar a sincronização, `stg_unidade_saude`, `unidade_saude`, `medico` e `lota` possuem dados consistentes e eventuais rejeições aparecem em `etl_audit_log`.

#### `ISS-04` — Implementar ETL da ANVISA (Medicamentos) com sniffer de CSV, encoding e Staging
- **Prioridade:** `P0 - Crítico` | **Labels:** `etl`, `anvisa`, `staging`
- **Dependências:** `ISS-01`
- **Contexto:** A tabela `medicamento` está vazia (`0` linhas). O `.env.example` já prevê `ANVISA_CSV_PATH=data/raw/anvisa_medicamentos.csv`, mas nenhum código lê ou importa esse catálogo.
- **Tasks:**
  - [ ] Criar `src/cdss_juntamed/services/anvisa_etl_service.py` (atrás de uma porta em `domain/ports.py`).
  - [ ] Implementar detecção automática de delimitador (`;` ou `,`) e encoding (`utf-8-sig`, `utf-8`, `latin-1`/`iso-8859-1`).
  - [ ] Normalizar campos: `num_registro` (13 caracteres, rejeitando nulos/malformados), `nome_produto`, `situacao_registro` (`VÁLIDO`/`ATIVO` $\rightarrow$ `VALIDO`; demais $\rightarrow$ `INATIVO`/`CANCELADO`), e derivação determinística de `categoria_risco_renal` (`BAIXO`, `MODERADO`, `ALTO`) por princípio ativo/classe terapêutica (ex.: vancomicina, gentamicina, amicacina, anfotericina B, AINEs, meropenem).
  - [ ] Inserir lote bruto em `stg_medicamento`, gravar linhas inválidas em `etl_audit_log` e promover registros válidos para `medicamento` com upsert idempotente em transação única.
  - [ ] Incluir opção de download/amostra oficial reproduzível da fonte aberta ANVISA (ou dataset mínimo de fármacos hospitalares reais como Meropenem e Vancomicina para testes rápidos sem internet).
- **Critérios de Aceite:**
  - Carga de medicamentos popula `medicamento` com fármacos válidos e inativos para validar bloqueio `R8` e alertas renais na Spec 3.
  - Linhas sem `num_registro` ou inválidas são registradas em `etl_audit_log` sem abortar o lote.

#### `ISS-05` — Implementar ETL do MIMIC-IV Clinical Demo (`patients`, `admissions`, `labevents`, `d_labitems`) com 1FN, 3FN e deduplicação
- **Prioridade:** `P0 - Crítico` | **Labels:** `etl`, `mimic-iv`, `1fn-3fn`
- **Dependências:** `ISS-01`, `ISS-03`
- **Contexto:** `paciente`, `paciente_alergia`, `atendimento` e `exame_clinico` estão vazios (`0` linhas). Sem eles, Spec 1 (`listar_exames_criticos`), Spec 2 (`convocar_junta`) e Spec 3 (`prescrever`) não têm dados clínicos reais.
- **Tasks:**
  - [ ] Criar `src/cdss_juntamed/services/mimic_etl_service.py` lendo `MIMIC_DIR_PATH` (`patients.csv`, `admissions.csv`, `labevents.csv`, `d_labitems.csv`, suportando `.csv` e `.csv.gz`).
  - [ ] Gravar dados brutos em `stg_paciente`, `stg_atendimento` e `stg_exame_clinico`.
  - [ ] Aplicar transformações determinísticas previstas na Entrega 2:
    - [ ] **1FN:** explodir lista textual de `alergias_brutas` para linhas atômicas em `paciente_alergia`.
    - [ ] **3FN:** manter catálogo `itemid <-> item_name` normalizado em `catalogo_exame`.
    - [ ] **Sanitização:** coerção decimal vírgula $\rightarrow$ ponto (`"1,8"` $\rightarrow$ `1.8`), fallback `'UNID_NAO_INFORMADA'` para unidade ausente, cálculo determinístico de `flag_anormal` com base em faixas clínicas de referência (ex.: creatinina `> 1.5 mg/dL`, lactato `> 2.0 mmol/L`, plaquetas `< 150 K/uL`, bilirrubina `> 1.2 mg/dL`, leucócitos fora de `4..11 K/uL`).
    - [ ] **Deduplicação:** eliminar exames duplicados por `(hadm_id, itemid, charttime)` via janela `ROW_NUMBER() OVER (PARTITION BY ...)` (ou agrupamento equivalente no Python/SQL) e gerar `seq_exame` sequencial por `hadm_id`.
  - [ ] Registrar inconsistências (ex.: `valuenum` não numérico, `hadm_id` ausente, `idade` fora da faixa) em `etl_audit_log`.
  - [ ] Criar utilitário de obtenção automática da fonte pública PhysioNet MIMIC-IV Demo (sem versionar a base completa no Git nem no `.zip`).
- **Critérios de Aceite:**
  - Execução do ETL popula pacientes, alergias em 1FN, atendimentos vinculados a `medico`/`unidade_saude` válidos (`R1–R3`) e exames laboratoriais em 3FN (`R4`).
  - Reexecutar o ETL não duplica exames nem pacientes (idempotência).

#### `ISS-06` — Criar script único e idempotente de carga de dados (`scripts/carregar_dados.py`)
- **Prioridade:** `P1 - Alto` | **Labels:** `etl`, `cli`, `entrega-3`
- **Dependências:** `ISS-03`, `ISS-04`, `ISS-05`, `ISS-09`
- **Contexto:** A Entrega 3 exige explicitamente um "script de carga" que obtém os dados das fontes públicas e prepara o banco em máquina limpa.
- **Tasks:**
  - [ ] Criar `scripts/carregar_dados.py` (executável via `uv run python scripts/carregar_dados.py`) com flags úteis (`--modo web|local|demo`, `--baixar-fontes`, `--limite-cnes`, `--limite-mimic`).
  - [ ] Garantir ordem transacional correta: Inicializar schema + seeds (`diretriz_clinica`, `agente_ia`, `catalogo_exame`) $\rightarrow$ ETL CNES (`unidade_saude`, `medico`, `lota`) $\rightarrow$ ETL ANVISA (`medicamento`) $\rightarrow$ ETL MIMIC-IV (`paciente`, `paciente_alergia`, `atendimento`, `exame_clinico`) $\rightarrow$ Recálculo do escore SOFA (`FN-10`) para os atendimentos carregados.
  - [ ] Imprimir relatório resumido no terminal com totais inseridos/atualizados e quantidade de rejeições gravadas em `etl_audit_log`.
- **Critérios de Aceite:**
  - Em um banco vazio recém-criado, um único comando popula todas as tabelas necessárias para demonstrar `FN-01` a `FN-10` no frontend e nos testes.

---

### ÉPICO 3 — Catálogo Completo de Funções (`FN-01` a `FN-10`) e Transações ACID

#### `ISS-07` — Refinar catálogo (`FN-01`..`FN-05`, `FN-08`, `FN-09`) com DTOs tipados e paridade PL/pgSQL
- **Prioridade:** `P0 - Crítico` | **Labels:** `backend`, `sql`, `use-cases`
- **Dependências:** `ISS-01`, `ISS-02`
- **Contexto:** Os adaptadores e rotas HTTP para `FN-01`..`FN-05`, `FN-08`, `FN-09` e listagens de apoio já estão conectados ao `PostgresBancoService`, mas ainda operam com `dict`s crus e `FN-03` em `sql/04_funcoes_transacoes.sql` não retorna alergias/tempo de permanência.
- **Tasks:**
  - [x] **`FN-01` (`autenticar_e_consultar_corpo_clinico`):** consultar `medico` + `lota` + `unidade_saude` por `crm` (e filtro opcional `co_cnes`).
  - [x] **`FN-02` (`abrir_atendimento_clinico`):** validar `R1` (`lota`), `R2` (`paciente`), `R3` (`medico`) e inserir novo `atendimento` com `escore_sofa = 0`.
  - [ ] **`FN-03` (`consultar_historico_paciente`):** retornar ficha de `paciente`, lista de alergias (`paciente_alergia`) e histórico cronológico de `atendimento` com cálculo explícito de tempo de permanência quando houver `dischtime`.
  - [x] **`FN-04` (`registrar_resultado_exame`):** em transação isolada (`FOR UPDATE` no Postgres via PL/pgSQL), garantir existência do `atendimento`, fazer upsert do item em `catalogo_exame`, calcular `seq_exame = COALESCE(MAX(seq_exame), 0) + 1`, computar `flag_anormal` e inserir em `exame_clinico`.
  - [x] **`FN-05` (`listar_exames_criticos_atendimento`):** adicionar suporte real ao parâmetro `apenas_anormais: bool = True`.
  - [x] **`FN-08` (`consultar_deliberacoes_junta`):** listar sessões de junta de um atendimento ou detalhar uma sessão (`id_sessao`) com `parecer_agente`, `agente_ia` e `diretriz_clinica` via `fundamenta`.
  - [x] **`FN-09` (`buscar_diretrizes_clinicas_ativas`):** filtrar `diretriz_clinica` por termo clínico.
  - [x] Adicionar métodos de listagem de apoio à UI (`listar_atendimentos`, `listar_medicamentos`, `listar_prescricoes_atendimento`, `listar_auditoria_etl`).
- **Critérios de Aceite:**
  - Todas as 10 entidades do ERD estão cobertas e operacionais via casos de uso Python tipados.
  - `FN-04` serializa `seq_exame` sem colisão sob chamadas concorrentes.

#### `ISS-08` — Corrigir atomicidade e isolamento da Spec 3 (`FN-07` — `prescrever_medicamento_com_alerta`)
- **Prioridade:** `P0 - Crítico` | **Labels:** `backend`, `transactions`, `spec-3`
- **Dependências:** `ISS-01`, `ISS-02`
- **Contexto:** Hoje `PrescreverComAlertaUseCase` ainda faz 3 chamadas separadas ao `PostgresBancoService` (`buscar_medicamento`, `buscar_ultima_creatinina`, `registrar_prescricao`), abrindo 3 conexões distintas. Isso quebra o isolamento exigido pela Spec 3 (um exame de creatinina novo pode entrar entre a leitura e a gravação), apesar da função PL/pgSQL `prescrever_medicamento_com_alerta` já implementar `FOR SHARE` no PostgreSQL.
- **Tasks:**
  - [ ] Mover a operação transacional de `FN-07` para um método atômico único em `BancoPort` / `PostgresBancoService` (`prescrever_com_alerta_atomico`), utilizando a transação única `FOR SHARE` no PostgreSQL (`prescrever_medicamento_com_alerta` ou query equivalente retornando também `creatinina`, `nome_produto` e `categoria_risco_renal`):
    - [ ] Abrir transação única (`BEGIN` com `FOR SHARE` em `medicamento` e última creatinina).
    - [ ] Verificar existência de `atendimento(hadm_id)` (`NotFoundError` se ausente).
    - [ ] Ler `medicamento(num_registro)` e validar `situacao_registro == 'VALIDO'` (`R8`).
    - [ ] Ler última creatinina (`itemid = 50912`) dentro da mesma transação.
    - [ ] Calcular `alerta_renal` (`categoria_risco_renal in ('MODERADO', 'ALTO') and creatinina > 1.5`) e gerar `mensagem_orientativa` clínica.
    - [ ] Inserir em `prescreve` usando `CLOCK_TIMESTAMP()` (ou precisão de microssegundos) para evitar colisão de PK em gravações rápidas consecutivas na mesma transação/sessão.
  - [ ] Retornar `status_prescricao`, `alerta_renal`, `creatinina`, `nome_produto`, `categoria_risco_renal` e `mensagem_orientativa`.
- **Critérios de Aceite:**
  - Toda a leitura + validação + gravação de `FN-07` ocorre em transação única sem janelas de race condition.
  - Prescrever medicamento inativo (`R8`) ou para atendimento inexistente retorna erro de domínio claro sem gravar nada.

#### `ISS-09` — Implementar Motor Determinístico do Escore SOFA (`FN-10` — `calcular_escore_gravidade_sofa`)
- **Prioridade:** `P0 - Crítico` | **Labels:** `backend`, `clinical-logic`, `sql`
- **Dependências:** `ISS-07`
- **Contexto:** No `sql/04_funcoes_transacoes.sql` linha 297, `FN-10` usa `v_sofa := LEAST(24, v_anormais * 2)`, que é um placeholder não clínico; o adaptador atual apenas delega para essa função simplificada.
- **Tasks:**
  - [ ] Implementar cálculo clínico determinístico do escore SOFA (0–24) em módulo de domínio (`domain/clinical_scores.py`), pontuando os subescores laboratoriais disponíveis nos exames mais recentes do atendimento:
    - [ ] **Renal (Creatinina `50912` mg/dL):** `<1.2` (0), `1.2–1.9` (+1), `2.0–3.4` (+2), `3.5–4.9` (+3), `>=5.0` (+4).
    - [ ] **Coagulação (Plaquetas `51265` K/uL):** `>=150` (0), `<150` (+1), `<100` (+2), `<50` (+3), `<20` (+4).
    - [ ] **Hepático (Bilirrubina Total `50885` mg/dL):** `<1.2` (0), `1.2–1.9` (+1), `2.0–5.9` (+2), `6.0–11.9` (+3), `>=12.0` (+4).
    - [ ] **Marcadores complementares de gravidade (Lactato `50813` / Leucócitos `51301`):** documentar explicitamente o critério adotado para completar o índice quando sistemas não laboratoriais (PaO2/FiO2, Glasgow, PAM) não estiverem presentes no CSV demo.
  - [ ] Classificar risco de mortalidade associado (`BAIXO` 0–5, `MODERADO` 6–9, `ALTO` 10–14, `CRITICO` >=15).
  - [ ] Persistir `escore_sofa` em `atendimento` dentro de transação e atualizar `calcular_escore_gravidade_sofa` em `sql/04_funcoes_transacoes.sql` para manter paridade total entre SQL e Python.
- **Critérios de Aceite:**
  - `FN-10` atualiza `atendimento.escore_sofa` com resultado determinístico reproduzível e retorna o detalhamento dos subescores por órgão e categoria de risco.

---

### ÉPICO 4 — Junta Médica Multiagente (IA com Groq Free + Governança R6/R7)

#### `ISS-10` — Substituir `ModeloIAServiceStub` por `GroqModeloIAService` + Fallback Determinístico
- **Prioridade:** `P0 - Crítico` | **Labels:** `ai`, `groq`, `backend`
- **Dependências:** `ISS-01`
- **Contexto:** `src/cdss_juntamed/services/modelo_ia_service.py` atualmente contém apenas `ModeloIAServiceStub` que levanta `NotImplementedError`. O `.env.example` já define `GROQ_API_KEY` e `GROQ_MODEL=llama-3.1-8b-instant` (mencionando fallback determinístico se vazio).
- **Tasks:**
  - [ ] Implementar `GroqModeloIAService` em `src/cdss_juntamed/services/modelo_ia_service.py` consumindo a API Chat Completions da Groq (`https://api.groq.com/openai/v1/chat/completions`) via `requests` com `response_format={"type": "json_object"}` e `max_tokens` enxuto.
  - [ ] Enviar no prompt apenas o contexto clínico compacto: `hipotese_assistente`, resumo dos exames críticos recentes, alergias do paciente e a lista fechada de `diretriz_clinica` (`id_diretriz` + `titulo_protocolo`) e `agente_ia` cadastrados no banco.
  - [ ] Orquestrar os papéis da Junta Multiagente (mínimo 3 agentes ativos: **Sentinela SOFA**, **Red-Team Clínico / Advogado do Diabo** para combater viés de ancoragem, e **Farmacovigilância Renal / Auditor CONITEC**).
  - [ ] Implementar **Fallback Determinístico Clínico** (acionado automaticamente se `GROQ_API_KEY` estiver vazio ou se a API Groq falhar por rede/rate-limit, sinalizando `"modo_ia": "fallback_deterministico"` vs `"groq_llm"`), usando regras reais sobre creatinina, lactato, plaquetas, bilirrubina e diretrizes CONITEC cadastradas.
  - [ ] Configurar injeção em `dependencies/container.py` via variáveis de ambiente.
- **Critérios de Aceite:**
  - Com `GROQ_API_KEY` válida, a junta gera pareceres estruturados via LLM (`llama-3.1-8b-instant`) citando exclusivamente `id_diretriz` existentes.
  - Sem internet ou sem `GROQ_API_KEY`, o sistema funciona sem erros usando o fallback determinístico, permitindo demonstrações seguras.

#### `ISS-11` — Persistência ACID da Junta Deliberativa (`FN-06`), Cálculo de Discordância (`> 60%`) e Validação Humana
- **Prioridade:** `P0 - Crítico` | **Labels:** `backend`, `spec-2`, `transactions`, `governance`
- **Dependências:** `ISS-02`, `ISS-10`
- **Contexto:** `ConvocarJuntaUseCase` hoje apenas chama `_modelo_ia.gerar_parecer(...)` e não persiste nada em `sessao_junta`, `parecer_agente` nem `fundamenta`, nem calcula `indice_discordancia` ou valida `R6`/`R7`.
- **Tasks:**
  - [ ] Implementar cálculo determinístico de `indice_discordancia` (0.00 a 100.00%) comparando divergência entre hipóteses diagnósticas e níveis de risco emitidos pelos agentes em relação à hipótese inicial do médico.
  - [ ] Gerar alerta explícito de **Viés de Ancoragem** (`alerta_vies_ancoragem = True`) sempre que `indice_discordancia > 60.0` (e definir `status_sessao = 'REQUER_VALIDACAO_MEDICA'` quando risco elevado ou discordância > 60%).
  - [ ] Validar estritamente antes e dentro da transação:
    - [ ] Existência do `atendimento(hadm_id)` (`R5`).
    - [ ] Quantidade de pareceres `>= 2` e cada agente existente em `agente_ia` (`R6`).
    - [ ] Cada parecer possui `>= 1` diretriz existente em `diretriz_clinica` (`R7` — anti-alucinação).
  - [ ] Persistir em **transação única** (`sessao_junta` $\rightarrow$ `parecer_agente` com `num_parecer` sequencial $\rightarrow$ `fundamenta`), garantindo `ROLLBACK` total em caso de qualquer falha.
  - [ ] Implementar caso de uso e endpoint para **validação explícita do médico humano** sobre uma sessão com alerta elevado (atualizando `status_sessao = 'VALIDADA_MEDICO'`).
- **Critérios de Aceite:**
  - Toda convocação da Spec 2 grava `sessao_junta`, `parecer_agente` e `fundamenta` atomicamente.
  - Se um parecer tentar referenciar `id_diretriz` inexistente (`R7`) ou houver `< 2` pareceres (`R6`), nada é gravado no banco (`ROLLBACK` comprovado em teste).

---

### ÉPICO 5 — Evolução da API HTTP (FastAPI) e PostgreSQL via Docker

#### `ISS-12` — Migrar `http_api.py` para FastAPI com validação Pydantic, OpenAPI e padronização de dependências
- **Prioridade:** `P1 - Alto` | **Labels:** `api`, `fastapi`, `backend`
- **Dependências:** `ISS-07`, `ISS-08`, `ISS-09`, `ISS-11`
- **Contexto:** A aplicação FastAPI (`http_api.py`), os schemas Pydantic (`schemas.py`) e as dependências no `pyproject.toml` já foram implementados, restando apenas conectar o endpoint de carga completa de ETL (`POST /api/etl/carregar`) quando o Épico 2 for finalizado.
- **Tasks:**
  - [x] Adicionar `fastapi>=0.115.0` e `uvicorn[standard]>=0.32.0` às dependências principais em `pyproject.toml` e atualizar `uv.lock`.
  - [x] Criar aplicação FastAPI em `src/cdss_juntamed/controller/http_api.py` (mantendo `run_api.py` funcionando na porta `8000` com `uvicorn`).
  - [ ] Mapear todas as rotas REST com schemas Pydantic de request/response:
    - [x] `GET /health`
    - [x] `POST /api/cnes/sincronizar`
    - [ ] `POST /api/etl/carregar` (carga completa CNES + ANVISA + MIMIC-IV do Épico 2)
    - [x] `GET /api/etl/auditoria` (consulta `etl_audit_log`)
    - [x] `GET /api/unidades`, `GET /api/corpo-clinico` (`FN-01`)
    - [x] `GET /api/pacientes/{subject_id}/historico` (`FN-03`)
    - [x] `GET /api/atendimentos`, `POST /api/atendimentos` (`FN-02`)
    - [x] `GET /api/atendimentos/{hadm_id}/exames-criticos` (`FN-05`), `POST /api/atendimentos/{hadm_id}/exames` (`FN-04`)
    - [x] `POST /api/atendimentos/{hadm_id}/sofa` (`FN-10`)
    - [x] `GET /api/medicamentos`, `GET /api/atendimentos/{hadm_id}/prescricoes`, `POST /api/atendimentos/{hadm_id}/prescrever` (`FN-07`)
    - [x] `POST /api/atendimentos/{hadm_id}/junta` (`FN-06`), `GET /api/atendimentos/{hadm_id}/juntas`, `GET /api/juntas/{id_sessao}` (`FN-08`), `POST /api/juntas/{id_sessao}/validar`
    - [x] `GET /api/diretrizes` (`FN-09`)
  - [x] Adicionar exception handlers globais mapeando `ValidationError` $\rightarrow$ `400`, `NotFoundError` $\rightarrow$ `404`, `BusinessRuleError` / `ConflictError` $\rightarrow$ `409`, falhas externas $\rightarrow$ `502`.
- **Critérios de Aceite:**
  - Swagger UI acessível em `/docs` com todos os endpoints documentados.
  - Nenhum erro de payload inválido devolve 500; proxy do Vite (`/health`, `/api`) continua funcionando sem alterações de porta.

#### `ISS-13` — Implementar `PostgresBancoService` e ambiente `docker-compose.yml` (PostgreSQL exclusivo)
- **Prioridade:** `P1 - Alto` | **Labels:** `database`, `postgresql`, `docker`
- **Dependências:** `ISS-07`, `ISS-08`, `ISS-09`, `ISS-11`
- **Contexto:** O suporte a SQLite foi totalmente removido e o sistema agora opera exclusivamente via **PostgreSQL 16** (`sql/01..05`, `Dockerfile.postgres`, `docker-compose.yml` e `PostgresBancoService`).
- **Tasks:**
  - [x] Implementar `src/cdss_juntamed/services/postgres_service.py` cumprindo integralmente `BancoPort` usando `psycopg` (transações explícitas e chamadas às funções PL/pgSQL `sql/04_funcoes_transacoes.sql`).
  - [x] Implementar inicialização idempotente no PostgreSQL (executando `sql/01..05` caso o banco ainda esteja vazio).
  - [x] Conectar exclusivamente `PostgresBancoService` em `src/cdss_juntamed/dependencies/container.py` lendo `DATABASE_URL` ou `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` do `.env`.
  - [x] Criar `docker-compose.yml` e `Dockerfile.postgres` com serviço `postgres:16-alpine` (copiando `sql/01..05` para `/docker-entrypoint-initdb.d/`, volume persistente e `healthcheck`).
  - [ ] Validar execução ponta a ponta com `docker compose up -d` ativo em ambiente com daemon Docker em execução.

---

### ÉPICO 6 — Frontend Clínico Primoroso (`React + TypeScript + Vite`)

#### `ISS-14` — Refatorar painel principal para fluxo clínico completo (Corpo Clínico, Paciente/Atendimento, SOFA, Exames e Prescrições)
- **Prioridade:** `P1 - Alto` | **Labels:** `frontend`, `ux`, `react`
- **Dependências:** `ISS-12`
- **Contexto:** `frontend/src/App.tsx` hoje exibe `JSON.stringify` dentro de `<pre>`/`<p>`, usa `hadm_id` e `num_registro` hardcoded, e não permite navegar pelos atendimentos nem visualizar prescrições ou alergias.
- **Tasks:**
  - [ ] Quebrar `App.tsx` em componentes dedicados em `frontend/src/components/`:
    - [ ] `ClinicianContextBar.tsx`: seleção/autenticação do médico por CRM e unidade CNES (`FN-01`).
    - [ ] `PatientAdmissionPanel.tsx`: seletor de atendimento ativo (`hadm_id`), modal/form para abrir novo atendimento (`FN-02`), ficha do paciente com idade, gênero, badges vermelhos de alergias (`paciente_alergia` / `FN-03`) e histórico de internações.
    - [ ] `SofaSeverityCard.tsx`: indicador visual do **Escore SOFA (0–24)**, categoria de risco e botão para recalcular (`FN-10`).
    - [ ] `CriticalLabsPanel.tsx`: tabela clínica formatada de exames (`FN-05`) com toggle `Somente anormais`, destaque visual para valores críticos (`flag_anormal`), e formulário para registrar novo resultado laboratorial (`FN-04`).
    - [ ] `PrescriptionPanel.tsx`: busca/select de medicamentos ANVISA (mostrando `situacao_registro` e `categoria_risco_renal`), formulário de posologia, banner de **Alerta Renal** (`creatinina > 1.5 mg/dL`) com orientação clínica (`FN-07`) e tabela de prescrições já emitidas no atendimento.
  - [ ] Atualizar `frontend/src/types/api.ts` e `frontend/src/services/apiClient.ts` para cobrir todos os novos endpoints tipados.
- **Critérios de Aceite:**
  - Zero `JSON.stringify` bruto exibido para o usuário final na tela clínica.
  - Fluxo completo: selecionar/abrir atendimento $\rightarrow$ consultar/inserir exame $\rightarrow$ recalcular SOFA $\rightarrow$ prescrever com alerta renal funcionando pela interface.

#### `ISS-15` — Construir interface da Junta Médica Multiagente, Discordância e Diretrizes CONITEC (`FN-06`, `FN-08`, `FN-09`)
- **Prioridade:** `P1 - Alto` | **Labels:** `frontend`, `ai-ui`, `spec-2`
- **Dependências:** `ISS-11`, `ISS-12`, `ISS-14`
- **Contexto:** Hoje a seção "4. Spec 2 — Junta Médica" é um único input + botão "Testar Stub da Junta" que reutiliza `hadmExames` e imprime a resposta HTTP crua.
- **Tasks:**
  - [ ] Criar `frontend/src/components/MedicalBoardPanel.tsx`:
    - [ ] Formulário para informar a **hipótese diagnóstica inicial** do médico assistente e selecionar os agentes participantes (mínimo 2, padrão todos os 4).
    - [ ] Exibição do **Medidor de Discordância (0–100%)** e alerta destacado de **Viés de Ancoragem** quando `indice_discordancia > 60%`.
    - [ ] Cards individuais por agente (`Sentinela SOFA`, `Red-Team Clínico`, `Farmacovigilância Renal`, `Auditor CONITEC`) exibindo hipótese sugerida, risco detectado, texto do parecer e badge indicando modo (`Groq LLM` ou `Fallback Determinístico`).
    - [ ] Links clicáveis das diretrizes CONITEC/SUS (`url_protocolo`) vinculadas a cada parecer via `FUNDAMENTA` (`R7`).
    - [ ] Botão de **Validação Explícita do Médico** quando `status_sessao` exigir revisão humana.
    - [ ] Histórico de sessões anteriores do atendimento (`FN-08`) e buscador de diretrizes clínicas (`FN-09`).
- **Critérios de Aceite:**
  - Médico consegue convocar a Junta para o atendimento selecionado, inspecionar o contraponto do Red-Team, clicar nas diretrizes CONITEC e validar a sessão na UI.

#### `ISS-16` — Painel de Governança/ETL, atualização do Diagrama de Arquitetura e Polimento UI/UX + A11y
- **Prioridade:** `P2 - Médio` | **Labels:** `frontend`, `a11y`, `polish`
- **Dependências:** `ISS-14`, `ISS-15`
- **Contexto:** `ArchitectureDiagram.tsx` ainda mostra "Application (sem DTOs ainda)" e "Modelo IA (Stub / Groq Free a fazer)", e não há visibilidade na UI sobre os dados carregados por ETL nem sobre `etl_audit_log`.
- **Tasks:**
  - [ ] Criar aba/visão `DataGovernancePanel.tsx`: botões de sincronização CNES e carga ETL, contadores por tabela, visualizador da tabela `etl_audit_log` (registros rejeitados e motivos) e indicador do status do PostgreSQL.
  - [ ] Atualizar `frontend/src/components/ArchitectureDiagram.tsx` para refletir a arquitetura final completa (React/Vite $\rightarrow$ FastAPI $\rightarrow$ Application + DTOs $\rightarrow$ Domain Ports/R1–R8 $\rightarrow$ PostgreSQL + ETL Staging + Groq/Fallback).
  - [ ] Polimento visual em `frontend/src/index.css`: hierarquia tipográfica hospitalar, estados de carregamento (skeleton/spinner), empty states instrutivos, mensagens de erro amigáveis e responsividade mobile/desktop.
  - [ ] Auditoria de Acessibilidade (WCAG AA): contraste de texto/badges, foco visível por teclado, `aria-live` para alertas renais e alertas de viés, `aria-label` nos controles e tabelas semânticas.
- **Critérios de Aceite:**
  - `npm run lint` (`oxlint`) e `npm run build` (`tsc -b && vite build`) passam com zero warnings/erros.
  - Navegação completa utilizável apenas via teclado e legível em telas pequenas e grandes.

---

### ÉPICO 7 — Qualidade, Testes Automatizados, CI/CD e Observabilidade

#### `ISS-17` — Criar suíte completa de testes automatizados (`pytest`) em `tests/`
- **Prioridade:** `P0 - Crítico` | **Labels:** `tests`, `pytest`, `quality`
- **Dependências:** `ISS-06`, `ISS-08`, `ISS-09`, `ISS-11`, `ISS-12`
- **Contexto:** `pyproject.toml` já declara `dev = ["pytest>=8.0.0"]`, mas ainda não existe nenhum diretório `tests/` nem casos de teste no repositório.
- **Tasks:**
  - [ ] Criar estrutura `tests/unit/`, `tests/integration/` e `tests/conftest.py` (usando banco de teste/rollback isolado no PostgreSQL para integração e mocks para unitários).
  - [ ] **Testes Unitários:**
    - [ ] Validações de Entidades e Value Objects (`idade`, `crm`, `co_cnes`, `num_registro`).
    - [ ] Motor determinístico de escore SOFA (`0–24`) e categorias de risco.
    - [ ] Cálculo de `indice_discordancia` e disparo do alerta `> 60%`.
    - [ ] Sanitização ETL (sniffer CSV `,`/`;`, encoding `latin-1`, vírgula decimal `"1,5"`, explosão 1FN de alergias).
  - [ ] **Testes de Integração (PostgreSQL + Regras R1–R8):**
    - [ ] Fluxo completo `FN-01` a `FN-10`.
    - [ ] Concorrência/serialização de `seq_exame` em `FN-04` (`FOR UPDATE`).
    - [ ] Atomicidade da Spec 2 (`FN-06`): garantir `ROLLBACK` total quando `< 2` pareceres (`R6`) ou `id_diretriz` inválido (`R7` via trigger `DEFERRABLE`).
    - [ ] Atomicidade e bloqueio `R8` da Spec 3 (`FN-07` com `FOR SHARE`): medicamento inativo rejeitado; risco `ALTO` + creatinina `> 1.5` gera `alerta_renal = True`; creatinina `<= 1.5` gera `alerta_renal = False`.
    - [ ] Gravação de rejeições em `etl_audit_log` sem abortar lote válido.
  - [ ] **Testes de API e Mocks:**
    - [ ] Testar endpoints FastAPI via `TestClient` (200/201/400/404/409/422).
    - [ ] Testar `CnesWebService` e `GroqModeloIAService` com mocks HTTP (sucesso, timeout e fallback determinístico).
- **Critérios de Aceite:**
  - `uv run --extra dev pytest` executa toda a suíte unitária e de integração PostgreSQL/API com 100% de aprovação.

#### `ISS-18` — Configurar Ferramentas de Qualidade (`ruff`, `mypy`) e Pipeline CI (`.github/workflows/ci.yml`)
- **Prioridade:** `P2 - Médio` | **Labels:** `ci`, `lint`, `devops`
- **Dependências:** `ISS-12`, `ISS-16`, `ISS-17`
- **Contexto:** Não há configuração de linter/type-checker Python nem workflow automatizado para garantir que backend e frontend continuem íntegros a cada alteração.
- **Tasks:**
  - [ ] Adicionar `ruff` e `mypy` em `[project.optional-dependencies] dev` no `pyproject.toml` e configurar regras de lint/formatação/tipagem.
  - [ ] Configurar logging estruturado no backend (`logging`) garantindo que credenciais como `GROQ_API_KEY` nunca apareçam em logs ou respostas HTTP.
  - [ ] Revisar `.env.example` e `.gitignore` garantindo alinhamento total com todas as variáveis usadas no código.
  - [ ] Criar `.github/workflows/ci.yml` executando:
    - [ ] Backend: `uv sync --extra dev`, `ruff check`, `mypy src/`, `pytest`.
    - [ ] Frontend: `npm ci`, `npm run lint`, `npm run build`.
- **Critérios de Aceite:**
  - `ruff check`, `mypy src/`, `pytest`, `oxlint` e `vite build` passam limpos tanto localmente quanto no CI.

---

### ÉPICO 8 — Entregáveis Acadêmicos Finais (`docs/entrega_3.pdf` — IMD0401 / UFRN)

#### `ISS-19` — Revisar Etapas 1 a 3 do Relatório PDF e registrar Histórico de Correções
- **Prioridade:** `P0 - Crítico` | **Labels:** `docs`, `entrega-3`, `relatorio`
- **Dependências:** `ISS-01`, `ISS-09`
- **Contexto:** O edital `docs/entrega_3.pdf` (Itens 02(a)–(d)) determina que o relatório final acumula as Etapas 1 a 4, registra explicitamente o que mudou após a correção da Entrega 2 e inclui todos os diagramas/specs/DDL legíveis dentro do próprio PDF. Na leitura de `docs/Entrega 1 e 2 ja feitas - Banco de Dados.pdf` foram notados pequenos problemas editoriais a corrigir.
- **Tasks:**
  - [ ] Atualizar Capa com título do projeto, nomes e matrículas (`MARIA CLARA SILVA BRITO - 20240022780`, `MATHEUS VINÍCIUS SILVA FREIRE DE CASTRO - 20240032730`), número da entrega (`Entrega 3`) e data.
  - [ ] Criar seção **Histórico de Alterações (Etapas 1–3)** documentando cada ajuste pós-Entrega 2 e sua justificativa (ex.: normalização 1FN `paciente_alergia`, 3FN `catalogo_exame`, inclusão de `etl_audit_log` / `stg_*`, refinamento do cálculo SOFA em `FN-10` e detalhamento de `R1–R8`).
  - [ ] Corrigir gralhas e formatação encontradas no documento da Entrega 2:
    - [ ] Título "Etapa 2 - Requisu" $\rightarrow$ "Etapa 2 - Requisitos de dados", numeração consistente das seções conforme ordem obrigatória do item 02(b) (Premissas $\rightarrow$ Etapa 1 $\rightarrow$ Etapa 2 $\rightarrow$ Etapa 3 $\rightarrow$ Etapa 4).
    - [ ] Ajustar largura/quebra das tabelas cortadas (páginas 8–10 e 21 do PDF anterior) para que nenhuma coluna fique truncada.
    - [ ] Exportar e inserir o **ERD na notação de Chen** em alta resolução e totalmente legível dentro do PDF (conforme legenda da disciplina).
- **Critérios de Aceite:**
  - Seções 1 a 10 completas, na ordem exata do edital, sem tabelas cortadas e com histórico rastreável de todas as correções.

#### `ISS-20` — Redigir Etapa 4 (Itens 11, 12 e 13) completa no Relatório Final em PDF
- **Prioridade:** `P0 - Crítico` | **Labels:** `docs`, `entrega-3`, `relatorio`
- **Dependências:** `ISS-13`, `ISS-15`, `ISS-17`, `ISS-19`
- **Contexto:** Falta redigir toda a Parte V (Etapa 4 · Projeto Lógico e Protótipo) conforme os itens 11, 12 e 13 de `docs/entrega_3.pdf`.
- **Tasks:**
  - [ ] **Item 11 — A escolha do banco de dados:**
    - [ ] Especificar modelo relacional (OLTP), SGBD e versão (**PostgreSQL 16** via Docker / execução local), explicando como é executado.
    - [ ] Justificar com base nas funções da Etapa 3 (`FN-01`..`FN-10`): integridade referencial rígida (`R1`–`R8`), atomicidade ACID multi-tabela (`FN-06`), locks explícitos (`FOR UPDATE` em `FN-04`, `FOR SHARE` em `FN-07`) e constraint trigger `DEFERRABLE` (`R7`).
    - [ ] Descrever **o preço da escolha** em relação a modelo alternativo (ex.: Banco de Documentos / MongoDB ou Grafo) — rigidez de schema para dados heterogêneos clínicos e necessidade de `JOIN`s — e como o grupo contorna (tabelas `stg_*` flexíveis + `catalogo_exame` 3FN + JSON estruturado na camada de IA antes da persistência).
  - [ ] **Item 12 — O esquema lógico:**
    - [ ] Mapear rastreavelmente cada entidade e relacionamento do ERD (1:N, N:M como `LOTA`, `FUNDAMENTA`, `PRESCREVE`, entidades fracas `EXAME_CLINICO`, `PARECER_AGENTE`, multivalorado `PACIENTE_ALERGIA`).
    - [ ] Demonstrar formalmente que todas as tabelas estão em **3FN** (1FN via `paciente_alergia`, 2FN sem dependências parciais em chaves compostas, 3FN via `catalogo_exame` eliminando `itemid -> item_name`).
    - [ ] Incluir o **DDL completo** legível dentro do PDF e justificar cada índice criado (`sql/03_indices.sql`) ligando às funções da Etapa 3.
  - [ ] **Item 13 — O protótipo da aplicação:**
    - [ ] Para cada função principal (especialmente Specs 1, 2 e 3, mais `FN-01`..`FN-10`), apresentar a query/comando SQL real enviado ao banco, um exemplo real de execução com saída capturada e explicação passo a passo.
    - [ ] Documentar as **diferenças entre o especificado nas etapas anteriores e o implementado**, com o motivo de cada mudança (ex.: `Groq` + fallback determinístico, `catalogo_exame`, `paciente_alergia` e `stg_*`/`etl_audit_log`).
- **Critérios de Aceite:**
  - PDF final gerado e revisado atendendo a 100% da rubrica de `docs/entrega_3.pdf` (Justificativa + Rastreabilidade entre regras, ERD, funções, esquema e código).

#### `ISS-21` — Criar `LEIAME.md`, script de empacotamento `.zip` e validar em máquina limpa
- **Prioridade:** `P0 - Crítico` | **Labels:** `docs`, `entrega-3`, `packaging`
- **Dependências:** `ISS-06`, `ISS-13`, `ISS-16`, `ISS-17`
- **Contexto:** Itens 02(e) e 13(a) de `docs/entrega_3.pdf` exigem que o `.zip` contenha código da aplicação, DDL, script de carga e um `LEIAME` explicando como subir o banco, carregar os dados da fonte e rodar a aplicação numa máquina limpa — **sem incluir a base pública inteira no `.zip`**.
- **Tasks:**
  - [ ] Escrever `LEIAME.md` objetivo na raiz com instruções passo a passo:
    - [ ] Pré-requisitos (`uv`, Node.js 20+, Docker / PostgreSQL 16).
    - [ ] Configuração do `.env` e inicialização do PostgreSQL via `docker compose up -d`.
    - [ ] Execução do script de carga pública (`scripts/carregar_dados.py`).
    - [ ] Inicialização do backend (`run_api.py`), frontend (`npm run dev`) e execução dos testes (`pytest`).
    - [ ] Roteiro de teste rápido das funções principais (`Spec 1`, `Spec 2`, `Spec 3`).
  - [ ] Criar script `scripts/gerar_zip_entrega.py` que monta o `.zip` limpo excluindo `.git`, `.venv`, `node_modules`, `frontend/dist`, `.pytest_cache`, `.env` e arquivos brutos pesados (`data/raw/`), mantendo apenas código, `sql/`, `scripts/`, `frontend/src`, `pyproject.toml`, `uv.lock`, `Dockerfile.postgres`, `docker-compose.yml` e `LEIAME.md`.
  - [ ] Realizar **teste de máquina limpa**: descompactar o `.zip` em um diretório isolado `/tmp/teste_limpo`, seguir literalmente o `LEIAME.md` e validar carga + execução completa.
- **Critérios de Aceite:**
  - `.zip` gerado com tamanho enxuto (sem base pública inteira nem `node_modules`/`.venv`).
  - Reprodução ponta a ponta bem-sucedida seguindo apenas o `LEIAME.md` em ambiente limpo.

#### `ISS-22` — Elaborar Slides da Apresentação (PDF) e Ensaio da Demo ao Vivo (10 minutos)
- **Prioridade:** `P1 - Alto` | **Labels:** `presentation`, `entrega-3`
- **Dependências:** `ISS-15`, `ISS-20`, `ISS-21`
- **Contexto:** Item 03 de `docs/entrega_3.pdf` exige envio dos slides em PDF no SIGAA junto ao relatório e ao `.zip`, além de apresentação de 10 minutos com demonstração ao vivo e capacidade de qualquer integrante explicar decisões de dados (Premissa d).
- **Tasks:**
  - [ ] Estruturar deck de slides enxuto (8–10 slides) cobrindo exatamente o roteiro oficial:
    - [ ] Dor real (viés de ancoragem e nefrotoxicidade em UTI) e quem sofre.
    - [ ] Fontes públicas (OpenDataSUS/CNES, ANVISA, PhysioNet MIMIC-IV Demo) e ETL com staging.
    - [ ] ERD na notação de Chen + principais decisões de modelagem (`EXAME_CLINICO`/`PARECER_AGENTE` fracas, `DIRETRIZ_CLINICA` forte para R7, `PRESCREVE` N:M).
    - [ ] Funções principais (`Spec 1`, `Spec 2`, `Spec 3`) e transações/índices.
    - [ ] Escolha do banco (PostgreSQL 16 + `BancoPort`) + preço da escolha + esquema lógico 3FN.
  - [ ] Preparar roteiro cronometrado de **10 minutos** (ex.: 6 min explicação + 3 min demonstração ao vivo no painel + 1 min conclusão) com fallback caso haja falha de rede durante a apresentação.
  - [ ] Exportar slides em PDF e revisar perguntas técnicas prováveis do docente para todos os membros do grupo.
- **Critérios de Aceite:**
  - Slides em PDF alinhados com o relatório e o código real; demonstração ao vivo ensaiada executando sobre os dados públicos carregados dentro dos 10 minutos.

---

## 4. Checklist Final de "Estado Primoroso" (Definition of Done)

- [ ] **Arquitetura e Código:** Clean Architecture com Entidades/Value Objects/DTOs tipados, `R1–R8` validados no domínio e zero `dict`s opacos entre camadas.
- [ ] **Dados e ETL:** 3 fontes públicas (CNES, ANVISA, MIMIC-IV Demo) passando por `stg_*` e `etl_audit_log`, respeitando 1FN (`paciente_alergia`) e 3FN (`catalogo_exame`).
- [ ] **Catálogo Completo:** Todas as 10 funções (`FN-01`..`FN-10`) implementadas, com SOFA clínico determinístico, atomicidade em `FN-04`/`FN-06`/`FN-07` e execução nativa via `PostgresBancoService` + PL/pgSQL.
- [ ] **IA Auditável:** Junta Multiagente integrada à Groq Free com fallback determinístico offline, cálculo de discordância (`> 60%` = alerta de viés), garantia estrutural de `R6`/`R7` e validação humana.
- [ ] **API e Frontend:** FastAPI com `/docs` e interface clínica React/TS responsiva, acessível (WCAG) e livre de outputs crus em JSON.
- [ ] **Qualidade:** Suíte `pytest` (unitária + integração + API), `ruff`, `mypy`, `oxlint`, `vite build` e CI verdes.
- [ ] **Entrega 3 (IMD0401):** Relatório final PDF (com histórico + Itens 11–13), `LEIAME.md` validado em máquina limpa, `.zip` enxuto e slides PDF prontos para apresentação de 10 minutos.
