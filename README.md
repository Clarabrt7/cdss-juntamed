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
[ Application ]  src/cdss_juntamed/application/     (dtos.py + use_cases.py)
                 │
[ Domain ]       src/cdss_juntamed/domain/          (entities.py, value_objects.py, exceptions.py, clinical_scores.py, ports.py)
                 ▲
                 │ implementa contratos
[ Services ]     src/cdss_juntamed/services/        (postgres_service.py, cnes_web_service.py, anvisa_etl_service.py, mimic_etl_service.py, modelo_ia_service.py [Groq + Fallback])
```

- **Banco de Dados:** **PostgreSQL 16** (`sql/01..05` + Docker em `docker-compose.yml` e `Dockerfile.postgres`), acessado exclusivamente via `PostgresBancoService` (`psycopg` v3) atrás de `BancoPort` e `dependencies/container.py`.
- **API HTTP:** **FastAPI** com validação **Pydantic v2**, handlers globais preservando `status_code` e código de regra (`R1–R8`), e documentação OpenAPI interativa em `/docs`.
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

## 3. O que Já Está Feito (Base Backend + PostgreSQL Pronta)

1. **Scripts SQL completos em 3FN (`sql/`) e Docker PostgreSQL:**
   - `01_ddl_tabelas.sql` (`paciente_alergia` em 1FN, `catalogo_exame` em 3FN), `02_ddl_staging_auditoria.sql`, `03_indices.sql`, `04_funcoes_transacoes.sql` (`FN-01`..`FN-10` com SOFA clínico determinístico, `FOR SHARE` + `CLOCK_TIMESTAMP()` em `FN-07` e trigger `DEFERRABLE` `R7`) e `05_seed_inicial.sql`.
   - `Dockerfile.postgres` e `docker-compose.yml` com volume persistente e `healthcheck`.
2. **Camada Domain Completa (`src/cdss_juntamed/domain/`):**
   - `exceptions.py` (`DomainError`, `ValidationError`, `NotFoundError`, `BusinessRuleError`, `ConflictError` com `rule_code` `R1–R8`).
   - `value_objects.py` (`CoCnes`, `Crm`, `NumRegistroAnvisa`, `Idade`, `MotivoAdmissao`, `EscoreSofa` e Enums clínicos).
   - `entities.py` (todas as entidades do ERD tipadas) e `clinical_scores.py` (cálculo determinístico do SOFA 0–24, `avaliar_flag_anormal` e `calcular_indice_discordancia` com alerta `> 60%`).
   - `ports.py`: contratos fechados de `BancoPort` (incluindo métodos `ingerir_lote_*_staging` para ETL), `FonteWebPort` e `ModeloIAPort`.
3. **Camada Application e Persistência ACID (`application/` + `services/postgres_service.py`):**
   - `dtos.py` e `use_cases.py` cobrindo `FN-01`..`FN-10` com cálculo de `tempo_permanencia_horas` (`FN-03`), transação atômica `FOR SHARE` (`FN-07`), orquestração e persistência ACID da Junta (`FN-06` com `R5`/`R6`/`R7` e índice de discordância) e auditoria ETL em `SincronizarCnesUseCase`.
   - `PostgresBancoService`: implementação completa de `BancoPort`, incluindo os métodos de staging (`ingerir_lote_cnes_staging`, `ingerir_lote_anvisa_staging`, `ingerir_lote_mimic_staging`, `registrar_auditoria_etl`).
4. **Controller / API FastAPI (`controller/`) e Base Frontend (`frontend/`):**
   - `CdssController`, `schemas.py` (Pydantic v2) e `http_api.py` (FastAPI com `/docs` e preservação de `status_code`/`regra` em erros).
   - Frontend MVP em React + TypeScript consumindo `/health`, CNES e formulários iniciais.

---

## 4. O que Ainda Resta (Somente Artefatos Documentais da Entrega 3)

1. **Relatório Final em PDF (`ISS-19` e `ISS-20`):** revisão/histórico das Etapas 1–3, ERD Chen legível e redação da Etapa 4 (Itens 11–13).
2. **Slides em PDF + Ensaio de 10 min (`ISS-22`):** apresentação e demonstração ao vivo.
3. **Empacotamento Final (`ISS-21`):** executar `python scripts/gerar_zip_entrega.py` e validar `LEIAME.md` em pasta limpa.

Para o detalhamento completo, consulte [TASKS_E_ISSUES.md](TASKS_E_ISSUES.md) e [LEIAME.md](LEIAME.md).
