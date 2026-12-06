# CDSS-JuntaMed — Clean Architecture (PostgreSQL + FastAPI + React/Vite + `uv`)

Sistema de Suporte à Decisão Clínica e Auditoria Prescritiva com Junta Médica Multiagente (**IMD0401 - Banco de Dados / UFRN**).

---

## 1. Desenho da Arquitetura Atual

```text
[ Frontend: React + TypeScript (Vite) ]
                 │  HTTP (fetch / proxy /api & /health)
                 ▼
[ Controller ]   src/cdss_juntamed/controller/      (cdss_controller.py + http_api.py [FastAPI] + schemas.py)
                 │
[ Dependencies ] src/cdss_juntamed/dependencies/    (container.py -> PostgresBancoService)
                 │
[ Application ]  src/cdss_juntamed/application/     (use_cases.py)
                 │
[ Domain ]       src/cdss_juntamed/domain/          (ports.py: BancoPort, FonteWebPort, ModeloIAPort)
                 ▲
                 │ implementa contratos
[ Services ]     src/cdss_juntamed/services/        (postgres_service.py, cnes_web_service.py, modelo_ia_service.py [stub])
```

- **Banco de Dados:** **PostgreSQL 16** (`sql/01..05` + Docker em `docker-compose.yml` e `Dockerfile.postgres`), acessado exclusivamente via `PostgresBancoService` (`psycopg` v3) atrás de `BancoPort` e `dependencies/container.py`.
- **API HTTP:** **FastAPI** com validação **Pydantic v2**, handlers globais de domínio (`400`/`404`/`409`/`501`/`502`) e documentação OpenAPI interativa em `/docs`.
- **Gerenciamento Python:** **`uv`** via `pyproject.toml` e `uv.lock` (com `requirements.txt` equivalente para referência).

---

## 2. Como Executar em Qualquer PC (Docker + `uv` + Vite)

### Pré-requisitos
- **Docker** e **Docker Compose** (ou instância local de **PostgreSQL 16**)
- [`uv`](https://docs.astral.sh/uv/) (Python package manager)
- **Node.js 20+** e **npm**

### Passo 1 — Subir o PostgreSQL (Docker)
```bash
cp .env.example .env
docker compose up -d --build
```
O container (`postgres:16-alpine`) aplica automaticamente os scripts `sql/01_ddl_tabelas.sql` a `sql/05_seed_inicial.sql` na inicialização do volume. Caso conecte a um PostgreSQL local vazio, o `PostgresBancoService.inicializar()` também aplica os scripts `sql/` automaticamente na primeira execução.

### Passo 2 — Ambiente Python e API FastAPI (Terminal 1)
```bash
uv sync
uv run python main.py      # Teste rápido CLI (CNES Web -> PostgreSQL)
uv run python run_api.py   # Sobe a API FastAPI em http://127.0.0.1:8000 (Swagger em /docs)
```

### Passo 3 — Frontend React + TypeScript via Vite (Terminal 2)
```bash
cd frontend
npm install
npm run dev                # Abre em http://localhost:5173 (proxy automático para :8000)
```

---

## 3. O que Já Está Feito

1. **Scripts SQL completos em 3FN (`sql/`) e Docker PostgreSQL:**
   - `01_ddl_tabelas.sql` (com `paciente_alergia` em 1FN e `catalogo_exame` em 3FN), `02_ddl_staging_auditoria.sql`, `03_indices.sql`, `04_funcoes_transacoes.sql` (`FN-01`..`FN-10` + trigger `DEFERRABLE` da regra `R7`) e `05_seed_inicial.sql`.
   - `Dockerfile.postgres` e `docker-compose.yml` com volume persistente e `healthcheck`.
2. **Backend em Clean Architecture (`src/cdss_juntamed/`):**
   - `domain/ports.py`: exceções (`DomainError`, `ValidationError`, `NotFoundError`, `BusinessRuleError`, `ConflictError`) e contratos (`BancoPort`, `FonteWebPort`, `ModeloIAPort`).
   - `application/use_cases.py`: casos de uso para `FN-01`..`FN-10`, listagens clínicas, validação humana da junta e auditoria ETL.
   - `services/`: `PostgresBancoService` (implementando integralmente os 20 métodos de `BancoPort` em PostgreSQL via `psycopg`), `CnesWebService` (consumo web direto sem download manual) e `ModeloIAServiceStub` (gancho para a Junta IA).
   - `controller/`: `CdssController`, `schemas.py` (Pydantic v2) e `http_api.py` (FastAPI com 23 rotas registradas, incluindo `/health`, `/docs`, `/api/cnes/sincronizar`, `/api/unidades`, `/api/corpo-clinico`, `/api/pacientes/{subject_id}/historico`, `/api/atendimentos`, `/api/atendimentos/{hadm_id}/exames-criticos`, `/api/atendimentos/{hadm_id}/exames`, `/api/atendimentos/{hadm_id}/sofa`, `/api/medicamentos`, `/api/atendimentos/{hadm_id}/prescricoes`, `/api/atendimentos/{hadm_id}/prescrever`, `/api/atendimentos/{hadm_id}/junta`, `/api/atendimentos/{hadm_id}/juntas`, `/api/juntas/{id_sessao}`, `/api/juntas/{id_sessao}/validar`, `/api/diretrizes` e `/api/etl/auditoria`).
   - `dependencies/container.py`: injeção de dependências conectada exclusivamente ao PostgreSQL.
3. **Frontend MVP (`frontend/`):**
   - Projeto React + TypeScript iniciado com Vite, exibindo o diagrama de arquitetura e consumindo `/health`, sincronização CNES Web $\rightarrow$ PostgreSQL, tabela responsiva de unidades e formulários de teste das Specs 1, 2 e 3.

---

## 4. O que Ainda Falta

- **Entidades, Value Objects e DTOs tipados** em `domain/` e `application/` + preservação de exceções `R1–R8` no `CdssController`.
- **ETL completo via Staging (`stg_*`) e `etl_audit_log`** para **CNES** (unidades + corpo clínico `medico`/`lota`), **ANVISA** (medicamentos) e **MIMIC-IV Demo** (pacientes, alergias 1FN, atendimentos e exames 3FN), mais `scripts/carregar_dados.py` e rota `POST /api/etl/carregar`.
- **Atomicidade única em `FN-07` (`FOR SHARE`) e motor clínico do Escore SOFA (`FN-10`):** refatorar `PrescreverComAlertaUseCase` para transação única e substituir `LEAST(24, v_anormais * 2)` pelo cálculo clínico determinístico do SOFA.
- **Implementação do modelo de IA** em `services/modelo_ia_service.py` (**Groq Free** + fallback determinístico offline) e persistência ACID da Junta (`FN-06` `convocar_junta_deliberativa`, índice de discordância + alerta de viés `> 60%`, regras `R5–R7`).
- **Evolução do Frontend Clínico (`frontend/src/`)** para substituir `JSON.stringify` por painéis clínicos dedicados e acessíveis (WCAG AA).
- **Testes automatizados (`tests/` com `pytest`), lint/tipagem (`ruff`, `mypy`) e CI**, além dos **entregáveis da Entrega 3** (relatório PDF revisado + Etapa 4 Itens 11–13, `LEIAME.md`, `.zip` limpo validado em máquina limpa e slides PDF).

---

## 5. Próximos Passos em Ordem de Execução (Roadmap `TASKS_E_ISSUES.md`)

1. **Fase 1 — Domínio, DTOs e Regras `R1–R8` (`ISS-01`, `ISS-02`):** tipar Entidades/Value Objects/DTOs e garantir propagação fiel das regras `R1–R8`.
2. **Fase 2 — ETL com Staging `stg_*` e `etl_audit_log` (`ISS-03` a `ISS-06`):** ingerir CNES (corpo clínico), ANVISA e MIMIC-IV Demo via `scripts/carregar_dados.py` e `POST /api/etl/carregar`.
3. **Fase 3 — Refinamento do Catálogo e Transações (`ISS-07`, `ISS-08`, `ISS-09`):** transação única `FOR SHARE` em `FN-07`, cálculo clínico determinístico de SOFA em `FN-10` e tempo de permanência em `FN-03`.
4. **Fase 4 — Junta Médica IA (`ISS-10`, `ISS-11`):** `GroqModeloIAService` + fallback determinístico + persistência ACID de `FN-06` com cálculo de discordância (`> 60%`).
5. **Fase 5 — Validação ao Vivo no Docker PostgreSQL (`ISS-12`, `ISS-13`):** validar todo o fluxo em `docker compose up -d --build` e integrar `POST /api/etl/carregar`.
6. **Fase 6 — Frontend Clínico Completo (`ISS-14` a `ISS-16`):** painéis clínicos React/TS por fluxo (corpo clínico, paciente/alergias, SOFA, exames, prescrições, Junta Multiagente e auditoria ETL).
7. **Fase 7 — Testes e CI (`ISS-17`, `ISS-18`):** suíte `pytest` (unitária, integração PostgreSQL e FastAPI `TestClient`), `ruff`, `mypy` e `.github/workflows/ci.yml`.
8. **Fase 8 — Entrega 3 IMD0401 (`ISS-19` a `ISS-22`):** revisão das Etapas 1–3 no PDF, redação da Etapa 4 (Itens 11–13), `LEIAME.md`, `.zip` limpo validado em máquina limpa e slides PDF (10 min).

Para o detalhamento completo de tasks e critérios de aceite, consulte [TASKS_E_ISSUES.md](TASKS_E_ISSUES.md).
