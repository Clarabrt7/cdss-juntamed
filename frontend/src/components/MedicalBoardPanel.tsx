import { useState, type FormEvent } from 'react';
import type {
  CorpoClinicoItem,
  DiretrizClinica,
  SessaoJunta,
  SessaoJuntaResponse,
} from '../types/api';

interface MedicalBoardPanelProps {
  hadmId: number | null;
  clinicoAtivo: CorpoClinicoItem | null;
  sessoesAnteriores: SessaoJunta[];
  sessaoDetalhada: SessaoJuntaResponse | null;
  diretrizes: DiretrizClinica[];
  convocando: boolean;
  validando: boolean;
  onConvocar: (hipotese: string, agentesIds: number[]) => Promise<void>;
  onInspecionarSessao: (idSessao: number) => Promise<void>;
  onValidarSessao: (idSessao: number, crm?: string, observacao?: string) => Promise<void>;
  onBuscarDiretrizes: (termo: string) => Promise<void>;
}

const AGENTES_JUNTA = [
  { id: 1, nome: 'Agente Sentinela SOFA', papel: 'Triagem e Disfunção Orgânica' },
  { id: 2, nome: 'Agente Red-Team Clínico', papel: 'Advogado do Diabo / Viés de Ancoragem' },
  { id: 3, nome: 'Agente Farmacovigilância Renal', papel: 'Nefrotoxicidade e Dose' },
  { id: 4, nome: 'Agente Auditor CONITEC', papel: 'Conformidade Protocolos SUS' },
];

function formatarDataHora(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });
}

export function MedicalBoardPanel({
  hadmId,
  clinicoAtivo,
  sessoesAnteriores,
  sessaoDetalhada,
  diretrizes,
  convocando,
  validando,
  onConvocar,
  onInspecionarSessao,
  onValidarSessao,
  onBuscarDiretrizes,
}: MedicalBoardPanelProps) {
  const [hipotese, setHipotese] = useState('Infecção urinária simples sem gravidade');
  const [agentesSelecionados, setAgentesSelecionados] = useState<number[]>([1, 2, 3, 4]);
  const [obsValidacao, setObsValidacao] = useState('');
  const [termoDiretriz, setTermoDiretriz] = useState('');

  function toggleAgente(id: number) {
    setAgentesSelecionados((atual) =>
      atual.includes(id) ? atual.filter((item) => item !== id) : [...atual, id],
    );
  }

  async function handleConvocar(e: FormEvent) {
    e.preventDefault();
    if (!hadmId || agentesSelecionados.length < 2 || hipotese.trim().length < 3) return;
    await onConvocar(hipotese.trim(), agentesSelecionados);
  }

  async function handleBuscarDiretriz(e: FormEvent) {
    e.preventDefault();
    await onBuscarDiretrizes(termoDiretriz);
  }

  const indice = sessaoDetalhada?.sessao.indice_discordancia ?? 0;
  const alertaVies = Boolean(sessaoDetalhada?.alerta_vies_ancoragem || indice > 60);

  return (
    <div className="stack">
      <section aria-labelledby="junta-titulo" className="card">
        <div className="section-head">
          <div>
            <h2 id="junta-titulo">Junta Médica Multiagente — Spec 2 (FN-06 · Regras R5–R7)</h2>
            <p className="hint">
              Deliberação ACID multiagente com combate ao viés de ancoragem e fundamentação obrigatória em
              diretrizes oficiais CONITEC/SUS (<code>FUNDAMENTA</code> + trigger <code>DEFERRABLE</code> R7).
            </p>
          </div>
        </div>

        {!hadmId ? (
          <p className="empty-state">Selecione um atendimento no Painel Clínico para convocar a Junta.</p>
        ) : (
          <form onSubmit={handleConvocar} className="form-stack">
            <div className="field">
              <label htmlFor="junta-hipotese">Hipótese Diagnóstica Inicial do Médico Assistente</label>
              <input
                id="junta-hipotese"
                type="text"
                minLength={3}
                maxLength={500}
                value={hipotese}
                onChange={(e) => setHipotese(e.target.value)}
                required
              />
            </div>

            <fieldset className="agents-fieldset">
              <legend>Agentes Especialistas Participantes (mínimo 2 — Regra R6)</legend>
              <div className="agents-grid">
                {AGENTES_JUNTA.map((ag) => {
                  const marcado = agentesSelecionados.includes(ag.id);
                  return (
                    <label key={ag.id} className={`agent-check ${marcado ? 'agent-check-on' : ''}`}>
                      <input
                        type="checkbox"
                        checked={marcado}
                        onChange={() => toggleAgente(ag.id)}
                      />
                      <span>
                        <strong>{ag.nome}</strong>
                        <small>{ag.papel}</small>
                      </span>
                    </label>
                  );
                })}
              </div>
              {agentesSelecionados.length < 2 && (
                <p role="alert" className="hint error-text">
                  Regra R6: selecione pelo menos 2 agentes para convocar a junta.
                </p>
              )}
            </fieldset>

            <div>
              <button
                type="submit"
                className="btn-primary"
                disabled={convocando || agentesSelecionados.length < 2}
              >
                {convocando ? 'Deliberando com a Junta...' : `Convocar Junta para Atendimento #${hadmId}`}
              </button>
            </div>
          </form>
        )}
      </section>

      {sessaoDetalhada && (
        <section aria-labelledby="delib-titulo" className="card">
          <div className="section-head">
            <div>
              <h2 id="delib-titulo">
                Deliberação — Sessão #{sessaoDetalhada.sessao.id_sessao} (Atendimento #
                {sessaoDetalhada.sessao.hadm_id})
              </h2>
              <p className="hint">
                Aberta em {formatarDataHora(sessaoDetalhada.sessao.data_hora_abertura)}
              </p>
            </div>
            <div className="badge-list">
              <span
                className={
                  sessaoDetalhada.sessao.status_sessao === 'VALIDADA_MEDICO' ||
                  sessaoDetalhada.sessao.status_sessao === 'CONCLUIDA'
                    ? 'badge badge-ok'
                    : 'badge badge-warn'
                }
              >
                Status: {sessaoDetalhada.sessao.status_sessao}
              </span>
              {sessaoDetalhada.modo_ia && (
                <span className="badge badge-info">
                  Motor IA:{' '}
                  {sessaoDetalhada.modo_ia === 'groq_llm'
                    ? 'Groq LLM'
                    : 'Fallback Determinístico'}
                </span>
              )}
            </div>
          </div>

          <div className="discordance-box">
            <div className="discordance-head">
              <strong>Índice de Discordância da Junta</strong>
              <strong className={alertaVies ? 'error-text' : undefined}>{indice.toFixed(1)}%</strong>
            </div>
            <div
              className="meter-track"
              role="progressbar"
              aria-label="Índice de discordância da junta médica"
              aria-valuenow={Math.round(indice)}
              aria-valuemin={0}
              aria-valuemax={100}
            >
              <div
                className={`meter-fill ${alertaVies ? 'meter-risk-critico' : 'meter-risk-baixo'}`}
                style={{ width: `${Math.min(100, Math.max(4, indice))}%` }}
              />
            </div>
          </div>

          {alertaVies && (
            <div role="alert" aria-live="assertive" className="alert-box alert-danger">
              <strong>⚠ Alerta de Viés de Ancoragem ({indice.toFixed(1)}% &gt; 60%)</strong>
              <p>
                A Junta detectou divergência clínica significativa em relação à hipótese inicial. Revise os
                pareceres do Red-Team e as diretrizes CONITEC antes de consolidar a conduta.
              </p>
            </div>
          )}

          {sessaoDetalhada.sessao.status_sessao === 'REQUER_VALIDACAO_MEDICA' && (
            <div className="subpanel form-inline">
              <div className="field grow">
                <label htmlFor="obs-validacao">Observação da Validação Médica (opcional)</label>
                <input
                  id="obs-validacao"
                  type="text"
                  placeholder="Ex.: Conduta ajustada conforme PCDT Sepse CONITEC"
                  value={obsValidacao}
                  onChange={(e) => setObsValidacao(e.target.value)}
                />
              </div>
              <button
                type="button"
                className="btn-primary"
                disabled={validando}
                onClick={async () => {
                  await onValidarSessao(
                    sessaoDetalhada.sessao.id_sessao,
                    clinicoAtivo?.crm,
                    obsValidacao.trim() || undefined,
                  );
                  setObsValidacao('');
                }}
              >
                {validando
                  ? 'Validando...'
                  : `Validar Sessão (${clinicoAtivo?.crm ?? 'Médico Assistente'})`}
              </button>
            </div>
          )}

          <div className="opinions-grid">
            {sessaoDetalhada.pareceres.map((p) => (
              <article key={p.num_parecer} className="opinion-card">
                <div className="opinion-head">
                  <div>
                    <h3>{p.nome_agente}</h3>
                    <p className="hint">{p.tipo_agente}</p>
                  </div>
                  <span className={`badge badge-risk-${p.risco_detectado.toLowerCase()}`}>
                    {p.risco_detectado}
                  </span>
                </div>

                <p className="opinion-hypothesis">
                  <strong>Hipótese sugerida:</strong> {p.hipotese_diagnostica}
                </p>
                <p className="opinion-text">{p.texto_parecer}</p>

                <div className="opinion-guidelines">
                  <span className="meta-label">Diretrizes CONITEC/SUS (Regra R7 · FUNDAMENTA):</span>
                  <ul>
                    {p.diretrizes.map((d) => (
                      <li key={d.id_diretriz}>
                        <a href={d.url_protocolo} target="_blank" rel="noreferrer">
                          [{d.id_diretriz}] {d.titulo_protocolo}
                        </a>
                      </li>
                    ))}
                  </ul>
                </div>
              </article>
            ))}
          </div>
        </section>
      )}

      <div className="grid-two">
        <section aria-labelledby="hist-juntas-titulo" className="card">
          <h2 id="hist-juntas-titulo">Sessões Anteriores do Atendimento (FN-08)</h2>
          {sessoesAnteriores.length === 0 ? (
            <p className="empty-state">Nenhuma sessão deliberada ainda para este atendimento.</p>
          ) : (
            <div tabIndex={0} role="region" aria-labelledby="hist-juntas-cap" className="table-wrapper">
              <table>
                <caption id="hist-juntas-cap">Histórico de sessões da Junta</caption>
                <thead>
                  <tr>
                    <th scope="col">Sessão</th>
                    <th scope="col">Data</th>
                    <th scope="col">Discordância</th>
                    <th scope="col">Status</th>
                    <th scope="col">Ação</th>
                  </tr>
                </thead>
                <tbody>
                  {sessoesAnteriores.map((s) => (
                    <tr key={s.id_sessao}>
                      <th scope="row">#{s.id_sessao}</th>
                      <td>{formatarDataHora(s.data_hora_abertura)}</td>
                      <td>{s.indice_discordancia.toFixed(1)}%</td>
                      <td>{s.status_sessao}</td>
                      <td>
                        <button
                          type="button"
                          className="btn-secondary btn-sm"
                          onClick={() => onInspecionarSessao(s.id_sessao)}
                        >
                          Abrir
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section aria-labelledby="diretrizes-titulo" className="card">
          <h2 id="diretrizes-titulo">Protocolos Oficiais CONITEC/SUS (FN-09)</h2>
          <form onSubmit={handleBuscarDiretriz} className="form-inline">
            <div className="field grow">
              <label htmlFor="busca-diretriz">Pesquisar protocolo</label>
              <input
                id="busca-diretriz"
                type="search"
                placeholder="Ex.: Sepse, Renal, SOFA..."
                value={termoDiretriz}
                onChange={(e) => setTermoDiretriz(e.target.value)}
              />
            </div>
            <button type="submit" className="btn-secondary">
              Buscar
            </button>
          </form>

          <ul className="guidelines-list">
            {diretrizes.length === 0 ? (
              <li className="empty-state">Nenhuma diretriz encontrada para o termo informado.</li>
            ) : (
              diretrizes.map((d) => (
                <li key={d.id_diretriz}>
                  <a href={d.url_protocolo} target="_blank" rel="noreferrer">
                    <strong>#{d.id_diretriz}</strong> — {d.titulo_protocolo}
                  </a>
                </li>
              ))
            )}
          </ul>
        </section>
      </div>
    </div>
  );
}
