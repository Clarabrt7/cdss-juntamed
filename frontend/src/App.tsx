import { useEffect, useState, type FormEvent } from 'react';
import { ArchitectureDiagram } from './components/ArchitectureDiagram';
import {
  convocarJunta,
  getHealth,
  listarExamesCriticos,
  listarUnidades,
  prescreverMedicamento,
  sincronizarCnes,
} from './services/apiClient';
import type { ExameCritico, HealthResponse, PrescricaoResponse, UnidadeSaude } from './types/api';

export function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [unidades, setUnidades] = useState<UnidadeSaude[]>([]);
  const [statusMsg, setStatusMsg] = useState<string>('Pronto para consultar a micro API.');
  const [erroMsg, setErroMsg] = useState<string>('');
  const [carregando, setCarregando] = useState<boolean>(false);

  // Spec 1: Exames críticos
  const [hadmExames, setHadmExames] = useState<string>('22595853');
  const [exames, setExames] = useState<ExameCritico[] | null>(null);

  // Spec 3: Prescrição com alerta renal
  const [hadmPresc, setHadmPresc] = useState<string>('22595853');
  const [numRegistro, setNumRegistro] = useState<string>('DT102350892');
  const [posologia, setPosologia] = useState<string>('1g IV a cada 12h');
  const [resPrescricao, setResPrescricao] = useState<PrescricaoResponse | null>(null);

  // Spec 2: Junta (stub IA)
  const [hipotese, setHipotese] = useState<string>('Infecção urinária simples');
  const [resJunta, setResJunta] = useState<string>('');

  useEffect(() => {
    let ativo = true;
    Promise.all([getHealth(), listarUnidades(10)])
      .then(([h, u]) => {
        if (!ativo) return;
        setHealth(h);
        setUnidades(u);
        setErroMsg('');
        setStatusMsg(`API conectada (${h.db_backend}). ${u.length} unidades carregadas do PostgreSQL.`);
      })
      .catch(() => {
        if (!ativo) return;
        setErroMsg('Micro API offline. Execute "uv run python run_api.py" na raiz do projeto.');
      });
    return () => {
      ativo = false;
    };
  }, []);

  async function handleSincronizarCnes() {
    setCarregando(true);
    setErroMsg('');
    setStatusMsg('Consultando API Web OpenDataSUS/CNES e gravando no PostgreSQL...');
    try {
      const res = await sincronizarCnes();
      const lista = await listarUnidades(10);
      setUnidades(lista);
      setStatusMsg(
        `Sincronização concluída: ${res.unidades_salvas} unidades salvas (${res.rejeitadas} rejeitadas).`,
      );
    } catch (err) {
      setErroMsg(err instanceof Error ? err.message : 'Erro ao sincronizar CNES.');
    } finally {
      setCarregando(false);
    }
  }

  async function handleBuscarExames(e: FormEvent) {
    e.preventDefault();
    setErroMsg('');
    const id = Number(hadmExames);
    if (!Number.isInteger(id) || id <= 0) {
      setErroMsg('Informe um hadm_id inteiro positivo.');
      return;
    }
    try {
      const res = await listarExamesCriticos(id, 20);
      if (!res.ok) {
        setErroMsg(res.erro ?? 'Erro ao buscar exames.');
        setExames([]);
        return;
      }
      setExames(res.exames ?? []);
      setStatusMsg(`Spec 1 consultada para hadm_id=${id}: ${(res.exames ?? []).length} exames críticos.`);
    } catch {
      setErroMsg('Falha de comunicação com a micro API.');
    }
  }

  async function handlePrescrever(e: FormEvent) {
    e.preventDefault();
    setErroMsg('');
    const id = Number(hadmPresc);
    try {
      const res = await prescreverMedicamento(id, numRegistro, posologia);
      setResPrescricao(res);
      if (!res.ok) {
        setErroMsg(res.erro ?? 'Prescrição recusada.');
      } else {
        setStatusMsg(`Prescrição gravada (alerta_renal=${String(res.alerta_renal)}).`);
      }
    } catch {
      setErroMsg('Falha de comunicação ao prescrever.');
    }
  }

  async function handleConvocarJunta(e: FormEvent) {
    e.preventDefault();
    setErroMsg('');
    try {
      const { status, payload } = await convocarJunta(Number(hadmExames) || 1, hipotese);
      setResJunta(`HTTP ${status}: ${JSON.stringify(payload)}`);
    } catch {
      setErroMsg('Falha ao chamar endpoint da junta.');
    }
  }

  return (
    <div className="layout">
      <a href="#conteudo-principal" className="skip-link visually-hidden">
        Ir para o conteúdo principal
      </a>

      <header className="topbar">
        <div>
          <h1>CDSS-JuntaMed — Painel MVP</h1>
          <p className="subtitle">Consumo da Micro API (Clean Architecture + PostgreSQL + CNES Web)</p>
        </div>
        <div className="health-pill" aria-live="polite">
          {health ? `API: ${health.status.toUpperCase()} (${health.db_backend})` : 'API: offline'}
        </div>
      </header>

      <main id="conteudo-principal" tabIndex={-1} className="stack">
        <div role="status" aria-live="polite" className="status-banner">
          {statusMsg}
        </div>
        {erroMsg && (
          <div role="alert" className="error-banner">
            {erroMsg}
          </div>
        )}

        <ArchitectureDiagram />

        <section aria-labelledby="cnes-titulo" className="card">
          <div className="section-head">
            <div>
              <h2 id="cnes-titulo">1. Dados Web (OpenDataSUS / CNES) no PostgreSQL</h2>
              <p className="hint">
                Consome diretamente a API pública do CNES sem download manual e persiste em <code>unidade_saude</code>.
              </p>
            </div>
            <button type="button" onClick={handleSincronizarCnes} disabled={carregando} className="btn-primary">
              {carregando ? 'Sincronizando...' : 'Sincronizar CNES Web'}
            </button>
          </div>

          <div tabIndex={0} role="region" aria-labelledby="unidades-caption" className="table-wrapper">
            <table>
              <caption id="unidades-caption">Unidades de saúde armazenadas no banco PostgreSQL</caption>
              <thead>
                <tr>
                  <th scope="col">CO_CNES</th>
                  <th scope="col">Nome Fantasia</th>
                  <th scope="col">Município</th>
                </tr>
              </thead>
              <tbody>
                {unidades.length === 0 ? (
                  <tr>
                    <td colSpan={3}>Nenhuma unidade carregada ainda. Clique em "Sincronizar CNES Web".</td>
                  </tr>
                ) : (
                  unidades.map((u) => (
                    <tr key={u.co_cnes}>
                      <th scope="row">{u.co_cnes}</th>
                      <td>{u.no_fantasia}</td>
                      <td>{u.codigo_municipio ?? '—'}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </section>

        <div className="grid-two">
          <section aria-labelledby="spec1-titulo" className="card">
            <h2 id="spec1-titulo">2. Spec 1 — Exames Críticos</h2>
            <form onSubmit={handleBuscarExames} className="form-stack">
              <div className="field">
                <label htmlFor="hadm-exames">ID do Atendimento (hadm_id)</label>
                <span id="hadm-exames-hint" className="hint">
                  Lê <code>exame_clinico</code> + <code>catalogo_exame</code> ordenados por <code>charttime DESC</code>.
                </span>
                <input
                  id="hadm-exames"
                  type="text"
                  inputMode="numeric"
                  aria-describedby="hadm-exames-hint"
                  value={hadmExames}
                  onChange={(e) => setHadmExames(e.target.value)}
                  required
                />
              </div>
              <button type="submit" className="btn-secondary">Consultar Exames Críticos</button>
            </form>

            {exames !== null && (
              <p className="result-box">
                {exames.length === 0
                  ? 'Nenhum exame crítico cadastrado para este atendimento no PostgreSQL atual.'
                  : JSON.stringify(exames, null, 2)}
              </p>
            )}
          </section>

          <section aria-labelledby="spec3-titulo" className="card">
            <h2 id="spec3-titulo">3. Spec 3 — Prescrição com Alerta Renal</h2>
            <form onSubmit={handlePrescrever} className="form-stack">
              <div className="field">
                <label htmlFor="hadm-presc">ID do Atendimento (hadm_id)</label>
                <input
                  id="hadm-presc"
                  type="text"
                  inputMode="numeric"
                  value={hadmPresc}
                  onChange={(e) => setHadmPresc(e.target.value)}
                  required
                />
              </div>
              <div className="field">
                <label htmlFor="num-reg">Registro ANVISA</label>
                <input
                  id="num-reg"
                  type="text"
                  value={numRegistro}
                  onChange={(e) => setNumRegistro(e.target.value)}
                  required
                />
              </div>
              <div className="field">
                <label htmlFor="posologia">Posologia</label>
                <input
                  id="posologia"
                  type="text"
                  value={posologia}
                  onChange={(e) => setPosologia(e.target.value)}
                  required
                />
              </div>
              <button type="submit" className="btn-secondary">Testar Prescrição (R8)</button>
            </form>

            {resPrescricao && (
              <pre className="result-box">{JSON.stringify(resPrescricao, null, 2)}</pre>
            )}
          </section>
        </div>

        <section aria-labelledby="spec2-titulo" className="card">
          <h2 id="spec2-titulo">4. Spec 2 — Junta Médica (Stub do Modelo IA)</h2>
          <form onSubmit={handleConvocarJunta} className="form-inline">
            <div className="field grow">
              <label htmlFor="hipotese">Hipótese Inicial do Médico</label>
              <input
                id="hipotese"
                type="text"
                value={hipotese}
                onChange={(e) => setHipotese(e.target.value)}
                required
              />
            </div>
            <button type="submit" className="btn-secondary">Testar Stub da Junta</button>
          </form>
          {resJunta && <pre className="result-box">{resJunta}</pre>}
        </section>
      </main>

      <footer className="footer">
        CDSS-JuntaMed · IMD0401 UFRN · Ambiente gerenciável via <code>uv</code>
      </footer>
    </div>
  );
}

export default App;
