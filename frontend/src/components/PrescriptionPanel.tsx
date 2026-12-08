import { useMemo, useState, type FormEvent } from 'react';
import type { Medicamento, PrescricaoItem, PrescricaoResponse } from '../types/api';

interface PrescriptionPanelProps {
  hadmId: number | null;
  medicamentos: Medicamento[];
  prescricoes: PrescricaoItem[];
  ultimaResposta: PrescricaoResponse | null;
  prescrevendo: boolean;
  onPrescrever: (numRegistro: string, posologia: string) => Promise<void>;
}

function formatarDataHora(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });
}

export function PrescriptionPanel({
  hadmId,
  medicamentos,
  prescricoes,
  ultimaResposta,
  prescrevendo,
  onPrescrever,
}: PrescriptionPanelProps) {
  const [filtro, setFiltro] = useState('');
  const [numRegistro, setNumRegistro] = useState('');
  const [posologia, setPosologia] = useState('1g IV a cada 12h (infusão em 60 min)');

  const medicamentosFiltrados = useMemo(() => {
    const termo = filtro.trim().toLowerCase();
    if (!termo) return medicamentos;
    return medicamentos.filter(
      (m) =>
        m.nome_produto.toLowerCase().includes(termo) ||
        m.num_registro.toLowerCase().includes(termo) ||
        m.categoria_risco_renal.toLowerCase().includes(termo),
    );
  }, [medicamentos, filtro]);

  const registroEfetivo =
    numRegistro || (medicamentosFiltrados.length > 0 ? medicamentosFiltrados[0].num_registro : '');

  const medSelecionado = useMemo(
    () => medicamentos.find((m) => m.num_registro === registroEfetivo) ?? null,
    [medicamentos, registroEfetivo],
  );

  const mapaMedicamentos = useMemo(() => {
    const mapa = new Map<string, Medicamento>();
    for (const m of medicamentos) mapa.set(m.num_registro, m);
    return mapa;
  }, [medicamentos]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!hadmId || !registroEfetivo || !posologia.trim()) return;
    await onPrescrever(registroEfetivo, posologia.trim());
  }

  return (
    <section aria-labelledby="presc-titulo" className="card">
      <div className="section-head">
        <div>
          <h2 id="presc-titulo">Prescrição Segura e Auditoria Renal — Spec 3 (FN-07 · Regra R8)</h2>
          <p className="hint">
            Bloqueio atômico <code>FOR SHARE</code> sobre medicamento ANVISA e última creatinina sérica (<code>50912</code>).
          </p>
        </div>
      </div>

      {!hadmId ? (
        <p className="empty-state">Selecione um atendimento para emitir e consultar prescrições.</p>
      ) : (
        <div className="stack">
          <form onSubmit={handleSubmit} className="form-stack">
            <div className="form-inline">
              <div className="field">
                <label htmlFor="filtro-med">Filtrar catálogo ANVISA</label>
                <input
                  id="filtro-med"
                  type="search"
                  placeholder="Ex.: Vancomicina, Meropenem, ALTO..."
                  value={filtro}
                  onChange={(e) => {
                    setFiltro(e.target.value);
                    setNumRegistro('');
                  }}
                />
              </div>

              <div className="field grow">
                <label htmlFor="select-med">Medicamento (Registro ANVISA)</label>
                <select
                  id="select-med"
                  value={registroEfetivo}
                  onChange={(e) => setNumRegistro(e.target.value)}
                  disabled={medicamentosFiltrados.length === 0}
                >
                  {medicamentosFiltrados.length === 0 ? (
                    <option value="">Nenhum medicamento carregado — execute a Carga ETL</option>
                  ) : (
                    medicamentosFiltrados.map((m) => (
                      <option key={m.num_registro} value={m.num_registro}>
                        [{m.situacao_registro} · Risco {m.categoria_risco_renal}] {m.nome_produto} ({m.num_registro})
                      </option>
                    ))
                  )}
                </select>
              </div>
            </div>

            {medSelecionado && (
              <div className="badge-list" aria-live="polite">
                <span
                  className={
                    medSelecionado.situacao_registro === 'VALIDO'
                      ? 'badge badge-ok'
                      : 'badge badge-danger'
                  }
                >
                  ANVISA: {medSelecionado.situacao_registro}
                </span>
                <span className={`badge badge-risk-${medSelecionado.categoria_risco_renal.toLowerCase()}`}>
                  Risco Renal: {medSelecionado.categoria_risco_renal}
                </span>
                {medSelecionado.situacao_registro !== 'VALIDO' && (
                  <span className="hint">
                    Medicamento não válido: tentativa de prescrição será bloqueada pela Regra R8 (HTTP 409).
                  </span>
                )}
              </div>
            )}

            <div className="form-inline">
              <div className="field grow">
                <label htmlFor="posologia-input">Posologia</label>
                <input
                  id="posologia-input"
                  type="text"
                  maxLength={200}
                  value={posologia}
                  onChange={(e) => setPosologia(e.target.value)}
                  required
                />
              </div>
              <button
                type="submit"
                className="btn-primary"
                disabled={prescrevendo || !registroEfetivo}
              >
                {prescrevendo ? 'Validando e gravando...' : 'Emitir Prescrição (FN-07)'}
              </button>
            </div>
          </form>

          {ultimaResposta && (
            <div
              role="alert"
              aria-live="assertive"
              className={
                !ultimaResposta.ok
                  ? 'alert-box alert-danger'
                  : ultimaResposta.alerta_renal
                    ? 'alert-box alert-warn'
                    : 'alert-box alert-ok'
              }
            >
              {!ultimaResposta.ok ? (
                <>
                  <strong>
                    Prescrição Bloqueada {ultimaResposta.regra ? `(${ultimaResposta.regra})` : ''}
                  </strong>
                  <p>{ultimaResposta.erro}</p>
                </>
              ) : (
                <>
                  <strong>
                    {ultimaResposta.alerta_renal
                      ? '⚠ Prescrição Gravada com ALERTA RENAL'
                      : '✓ Prescrição Gravada sem Alerta Renal'}
                  </strong>
                  <p>{ultimaResposta.mensagem_orientativa}</p>
                  {ultimaResposta.creatinina !== null && ultimaResposta.creatinina !== undefined && (
                    <p className="hint">
                      Última creatinina avaliada sob <code>FOR SHARE</code>:{' '}
                      <strong>{ultimaResposta.creatinina.toFixed(2)} mg/dL</strong>.
                    </p>
                  )}
                </>
              )}
            </div>
          )}

          <div tabIndex={0} role="region" aria-labelledby="presc-hist-cap" className="table-wrapper">
            <table>
              <caption id="presc-hist-cap">
                Prescrições emitidas no atendimento #{hadmId} ({prescricoes.length})
              </caption>
              <thead>
                <tr>
                  <th scope="col">Data / Hora</th>
                  <th scope="col">Medicamento</th>
                  <th scope="col">Posologia</th>
                  <th scope="col">Alerta Renal</th>
                </tr>
              </thead>
              <tbody>
                {prescricoes.length === 0 ? (
                  <tr>
                    <td colSpan={4}>Nenhuma prescrição registrada para este atendimento.</td>
                  </tr>
                ) : (
                  prescricoes.map((p, idx) => {
                    const med = mapaMedicamentos.get(p.num_registro);
                    return (
                      <tr
                        key={`${p.num_registro}-${p.data_prescricao}-${idx}`}
                        className={p.alerta_renal ? 'row-warn' : undefined}
                      >
                        <td>{formatarDataHora(p.data_prescricao)}</td>
                        <td>
                          <strong>{med?.nome_produto ?? p.num_registro}</strong>{' '}
                          <span className="muted-inline">({p.num_registro})</span>
                        </td>
                        <td>{p.posologia}</td>
                        <td>
                          {p.alerta_renal ? (
                            <span className="badge badge-warn">⚠ ALERTA RENAL</span>
                          ) : (
                            <span className="badge badge-ok">Normal</span>
                          )}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  );
}
