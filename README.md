# CDSS-JuntaMed — MVP Clean Architecture (SQLite + React/Vite + `uv`)

Sistema de Suporte à Decisão Clínica e Auditoria Prescritiva com Junta Médica Multiagente (**IMD0401 - Banco de Dados / UFRN**).

---

## 1. Desenho da Arquitetura Atual

```text
[ Frontend: React + TypeScript (Vite) ]
                 │  HTTP (fetch / proxy /api & /health)
                 ▼
[ Controller ]  src/cdss_juntamed/controller/      (cdss_controller.py + http_api.py)
                 │
[ Dependencies ] src/cdss_juntamed/dependencies/   (container.py -> troca DB_BACKEND)
                 │
[ Application ] src/cdss_juntamed/application/     (use_cases.py)
                 │
[ Domain ]      src/cdss_juntamed/domain/          (ports.py: BancoPort, FonteWebPort, ModeloIAPort)
                 ▲
                 │ implementa contratos
[ Services ]    src/cdss_juntamed/services/        (sqlite_service.py, cnes_web_service.py, modelo_ia_service.py [stub])
```

- **Banco ativo no MVP:** **SQLite** (`sql/sqlite/`), com integridade referencial (`PRAGMA foreign_keys = ON`), modo `WAL` e `BEGIN IMMEDIATE`, isolado atrás de `BancoPort` + `dependencies/container.py` para migrar facilmente para **PostgreSQL** (`sql/01..05`) quando desejado.
- **Gerenciamento Python:** **`uv`** via [pyproject.toml](file:///home/alomy/Projetos/cdss-juntamed/pyproject.toml) e `uv.lock` para replicação idêntica em qualquer PC.

---

## 2. Como Executar em Qualquer PC (com `uv` + Vite)

### Pré-requisitos
- [`uv`](https://docs.astral.sh/uv/) (Python package manager)
- **Node.js 20+** e **npm**

### Passo 1 — Ambiente Python e Micro API (Terminal 1)
```bash
cp .env.example .env
uv sync
uv run python main.py      # Teste rápido CLI (CNES Web -> SQLite)
uv run python run_api.py   # Sobe a micro API em http://127.0.0.1:8000
```

### Passo 2 — Frontend React + TypeScript via Vite (Terminal 2)
```bash
cd frontend
npm install
npm run dev                # Abre em http://localhost:5173 (proxy automático para :8000)
```

---

## 3. O que Já Está Feito

1. **Scripts SQL completos em 3FN (`sql/` e `sql/sqlite/`):**
   - **PostgreSQL (`sql/`):** `01_ddl_tabelas.sql` (com `paciente_alergia` em 1FN e `catalogo_exame` em 3FN), `02_ddl_staging_auditoria.sql`, `03_indices.sql`, `04_funcoes_transacoes.sql` (`FN-01`..`FN-10` + trigger `DEFERRABLE` da regra R7) e `05_seed_inicial.sql`.
   - **SQLite (`sql/sqlite/`):** `01_ddl_sqlite.sql`, `02_staging_auditoria_sqlite.sql`, `03_indices_sqlite.sql` e `04_seed_inicial_sqlite.sql`.
2. **Base da Clean Architecture em pastas (`src/cdss_juntamed/`):**
   - `domain/ports.py`: exceção base e contratos (`BancoPort`, `FonteWebPort`, `ModeloIAPort`).
   - `application/use_cases.py`: casos de uso base (`SincronizarCnesUseCase`, `ListarUnidadesUseCase`, `ListarExamesCriticosUseCase`, `PrescreverComAlertaUseCase`, `ConvocarJuntaUseCase`).
   - `services/`: `SqliteBancoService`, `CnesWebService` (consumo web direto sem download manual) e `ModeloIAServiceStub` (gancho pronto para o modelo de IA).
   - `controller/`: `CdssController` e `http_api.py` expondo `/health`, `/api/cnes/sincronizar`, `/api/unidades`, `/api/atendimentos/{id}/exames-criticos`, `/api/atendimentos/{id}/prescrever` e `/api/atendimentos/{id}/junta`.
   - `dependencies/container.py`: injeção de dependências pronta para alternar `DB_BACKEND`.
3. **Frontend MVP (`frontend/`):**
   - Projeto React + TypeScript iniciado com Vite, exibindo o desenho da arquitetura atual e consumindo ao vivo o `/health`, sincronização CNES Web $\rightarrow$ SQLite, tabela responsiva de unidades e formulários de teste das Specs 1, 2 e 3.
4. **Ambiente Python padronizado em `uv`:**
   - [pyproject.toml](file:///home/alomy/Projetos/cdss-juntamed/pyproject.toml) configurado para `uv sync` / `uv run`.

---

## 4. O que Ainda Falta

- **DTOs e Entidades/Value Objects tipados** em `domain/` e `application/` (substituindo os `dict`s do MVP base).
- **Consumo das demais fontes de dados** (catálogo de medicamentos ANVISA e pacientes/internações/exames do MIMIC-IV Demo ou massa mocada persistida no SQLite para testar Spec 1 e Spec 3 no front).
- **Tratamento de dados determinístico** (camada `stg_*` + `etl_audit_log`, validações de 1FN/3FN, regras `R1–R8`, cálculo determinístico do escore `SOFA`, índice de discordância + alerta de viés `> 60%` e checagem renal completa).
- **Implementação do modelo de IA** em `services/modelo_ia_service.py` (substituindo o `ModeloIAServiceStub` por chamada ao **Groq Free** com escopo enxuto + persistência de `sessao_junta`, `parecer_agente` e `fundamenta`).
- **Migração opcional de banco / FastAPI:** implementar `PostgresBancoService` em `services/` (usando `uv sync --extra postgres`) e, se desejado, migrar `http_api.py` para FastAPI.
- **Entrega acadêmica final (`docs/entrega_3.pdf`):** suíte `pytest`, `LEIAME.md` validado em máquina limpa, atualização do relatório PDF (Itens 11–13) e slides.

---

## 5. Próximos Passos em Ordem de Execução

Siga esta sequência para evoluir o MVP sem retrabalho:

1. **Passo 1 — Consumo Completo dos Dados (Web + Massa Pequena no SQLite):**
   - Manter o consumo web ao vivo do CNES (`CnesWebService`).
   - Adicionar um serviço de carga inicial para **ANVISA** (medicamentos) e **MIMIC-IV** (pacientes, atendimentos, exames de creatinina `50912` e lactato `50813`) — começando com massa pequena/mocada ou CSVs locais — para que o frontend consiga consultar exames (Spec 1) e prescrever medicamentos (Spec 3) com dados reais no SQLite.
2. **Passo 2 — Tratamento de Dados Determinístico (Staging, Normalização e Cálculos Clínicos):**
   - Passar os dados brutos pelas tabelas `stg_*` e registrar registros inválidos em `etl_audit_log`.
   - Implementar as validações determinísticas no backend:
     - **1FN/3FN:** explosão/atomicidade de alergias (`paciente_alergia`) e consistência `itemid <-> item_name` (`catalogo_exame`).
     - **Domínio e Regras `R1–R8`:** faixas numéricas, `CRM`, `co_cnes`, `num_registro` ANVISA, vínculo `lota` (`R1`), existência de atendimento (`R2–R5`) e bloqueio de medicamento inativo (`R8`).
     - **Motores determinísticos:** cálculo do **escore SOFA (0–24)** (`FN-10`), cálculo de **alerta renal** (`creatinina > 1.5 mg/dL`) e cálculo do **índice de discordância + alerta de viés (`> 60%`)**.
3. **Passo 3 — DTOs e Contratos Tipados na Arquitetura:**
   - Criar os DTOs de entrada/saída e entidades tipadas em `domain/` e `application/`, mantendo o `CdssController` e os `Ports` limpos.
4. **Passo 4 — Implementação do Modelo de IA (`ModeloIAService` com Groq Free):**
   - Substituir `ModeloIAServiceStub` em `src/cdss_juntamed/services/modelo_ia_service.py` pela integração com a API **Groq Free** (`llama-3.1-8b-instant`), enviando apenas o resumo curto dos exames críticos e diretrizes CONITEC cadastradas no banco (`max_tokens` enxuto e resposta JSON).
   - Validar que o retorno gera $\ge 2$ pareceres vinculados a diretrizes reais (`R6`, `R7`) e persistir em `sessao_junta`, `parecer_agente` e `fundamenta` em transação única com rollback em falha.
5. **Passo 5 — Evolução do Frontend, Migração para PostgreSQL (se aplicável) e Testes:**
   - Conectar o painel React/Vite ao retorno completo da Junta Médica (pareceres + índice de discordância + alerta de viés).
   - Caso migre para PostgreSQL, implementar `PostgresBancoService` seguindo `BancoPort`, instalar `uv sync --extra postgres` e alterar `DB_BACKEND=postgres` no `.env`.
   - Rodar testes automatizados (`uv run --extra dev pytest`) e gerar o pacote final da Entrega 3 (`LEIAME.md`, relatório PDF, slides e `.zip`).
