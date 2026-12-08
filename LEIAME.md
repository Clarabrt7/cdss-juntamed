# LEIAME — CDSS-JuntaMed (IMD0401 · Banco de Dados / UFRN)

Guia objetivo para subir o banco **PostgreSQL 16**, carregar os dados das fontes públicas (**OpenDataSUS/CNES**, **ANVISA** e **PhysioNet MIMIC-IV Demo**) e executar o protótipo em uma **máquina limpa**.

---

## 1. Pré-requisitos

- **Docker** e **Docker Compose** (ou instalação local de **PostgreSQL 16+**)
- **Python 3.10+** (com [`uv`](https://docs.astral.sh/uv/) ou `pip` + `venv`)
- **Node.js 20+** e **npm** (para o painel web React/TypeScript)

---

## 2. Configuração do Ambiente

Na raiz do projeto descompactado, crie o arquivo `.env` a partir do modelo:

```bash
cp .env.example .env
```

> **Windows (PowerShell):** `Copy-Item .env.example .env`

Variáveis principais em `.env`:
- `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` (padrão pronto para o `docker-compose.yml`).
- `GROQ_API_KEY` (opcional): se preenchida, a Junta Multiagente usa o LLM `llama-3.1-8b-instant` na Groq Free; se vazia ou offline, ativa automaticamente o **Fallback Determinístico Clínico**.

---

## 3. Subir o Banco de Dados (PostgreSQL 16)

```bash
docker compose up -d --build
```

O container `postgres:16-alpine` executa automaticamente os scripts em `sql/` na ordem numérica:
1. `sql/01_ddl_tabelas.sql` (esquema relacional em 3FN: 15 tabelas)
2. `sql/02_ddl_staging_auditoria.sql` (`stg_*` + `etl_audit_log`)
3. `sql/03_indices.sql` (índices B-Tree compostos para `Spec 1` e FKs críticas)
4. `sql/04_funcoes_transacoes.sql` (`FN-01`..`FN-10`, `FOR UPDATE`, `FOR SHARE` e trigger `DEFERRABLE` `R7`)
5. `sql/05_seed_inicial.sql` (diretrizes CONITEC/SUS, agentes da Junta e catálogo base de exames)

> Caso use um PostgreSQL local sem Docker, crie o banco `cdss_juntamed` e rode o Passo 4: o `PostgresBancoService.inicializar()` também aplica `sql/01..05` automaticamente se o banco estiver vazio.

---

## 4. Instalar Dependências Python e Carregar os Dados Públicos

### Com `uv` (recomendado):
```bash
uv sync
uv run python scripts/carregar_dados.py --modo auto --baixar-fontes
```

### Alternativa com `venv` + `pip`:
```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/carregar_dados.py --modo auto --baixar-fontes
```

### Modos disponíveis no script `scripts/carregar_dados.py`:
- `--modo auto --baixar-fontes`: consome a API OpenDataSUS/CNES ao vivo, baixa o CSV da ANVISA e os `.csv.gz` do PhysioNet MIMIC-IV Clinical Demo v2.2 para `data/raw/`, carrega tudo via staging (`stg_*`), grava inconsistências em `etl_audit_log` e recalcula o escore SOFA (`FN-10`).
- `--modo demo`: executa a carga completa idempotente usando amostra oficial reprodutível (funciona 100% offline para demonstrações rápidas).

---

## 5. Executar a Aplicação (API FastAPI + Painel Clínico React)

### Terminal 1 — Backend FastAPI (`http://127.0.0.1:8000` · Swagger em `/docs`):
```bash
uv run python run_api.py
# ou: python run_api.py
```

### Terminal 2 — Frontend React/TypeScript (`http://localhost:5173`):
```bash
cd frontend
npm install
npm run dev
```

---

## 6. Roteiro Rápido de Verificação das Funções Principais

Com a API e o Frontend rodando (`http://localhost:5173`):

1. **Corpo Clínico e Paciente (`FN-01`, `FN-02`, `FN-03`):**
   - No topo, verifique o médico e a unidade CNES ativos (vínculo `lota` — Regra `R1`).
   - Selecione o atendimento `#22595853` (ou qualquer atendimento carregado) para visualizar alergias em 1FN (`paciente_alergia`) e histórico de internações com tempo de permanência.
2. **Spec 1 — Exames Críticos e SOFA (`FN-04`, `FN-05`, `FN-10`):**
   - Veja os exames anormais ordenados por `charttime DESC` via índice `idx_exame_clinico_criticos`.
   - Clique em **Registrar Exame (FN-04)** para inserir uma nova medição (lock `FOR UPDATE`) e em **Recalcular SOFA**.
3. **Spec 3 — Prescrição Segura com Alerta Renal (`FN-07` · Regra `R8`):**
   - Prescreva um medicamento `VALIDO` de risco renal `ALTO` (ex.: Vancomicina) em paciente com creatinina `> 1.5 mg/dL` e observe o **Alerta Renal** gravado atomicamente sob `FOR SHARE`.
   - Tente prescrever um medicamento `INATIVO` ou `CANCELADO` e observe o bloqueio automático da Regra `R8` (`HTTP 409`).
4. **Spec 2 — Junta Médica Multiagente (`FN-06`, `FN-08`, `FN-09` · Regras `R5`–`R7`):**
   - Abra a aba **Junta Multiagente (Spec 2)**, informe uma hipótese inicial simples (ex.: `"Infecção urinária simples"`), mantenha ao menos 2 agentes marcados e clique em **Convocar Junta**.
   - Inspecione o **Índice de Discordância**, o alerta de **Viés de Ancoragem (`> 60%`)**, os links de protocolos CONITEC/SUS (`FUNDAMENTA` / `R7`) e clique em **Validar Sessão**.
5. **Governança e Auditoria ETL:**
   - Abra a aba **Governança & ETL** para consultar as unidades CNES, disparar a carga completa pela interface (`POST /api/etl/carregar`) e auditar registros rejeitados em `etl_audit_log`.
