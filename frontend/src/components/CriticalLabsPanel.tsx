import { useState, type FormEvent } from 'react';
import type { ExameCritico } from '../types/api';

interface CriticalLabsPanelProps {
  hadmId: number | null;
  exames: ExameCritico[];
  apenasAnormais: boolean;
  carregando: boolean;
  onToggleApenasAnormais: (valor: boolean) => void;
  onRegistrarExame: (payload: {
    itemid: number;
    item_name: string;
    valuenum: number;
    valueuom: string;
  }) => Promise<void>;
}

const MARCADORES_RAPIDOS = [
  { itemid: 50912, item_name: 'Creatinine', valueuom: 'mg/dL', sugestao: '2.4' },
  { itemid: 50813, item_name: 'Lactate', valueuom: 'mmol/L', sugestao: '3.2' },
  { itemid: 51265, item_name: 'Platelet Count', valueuom: 'K/uL', sugestao: '95' },
  { itemid: 50885, item_name: 'Bilirubin, Total', valueuom: 'mg/dL', sugestao: '2.1' },
  { itemid: 51301, item_name: 'White Blood Cells', valueuom: 'K/uL', sugestao: '17.5' },
];

function formatarDataHora(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });
}

export function CriticalLabsPanel({
  hadmId,
  exames,
  apenasAnormais,
  carregando,
  onToggleApenasAnormais,
  onRegistrarExame,
}: CriticalLabsPanelProps) {
  const [mostrarForm, setMostrarForm] = useState(false);
  const [itemid, setItemid] = useState<number>(50912);
  const [itemName, setItemName] = useState<string>('Creatinine');
  const [valuenum, setValuenum] = useState<string>('2.4');
  const [valueuom, setValueuom] = useState<string>('mg/dL');
  const [salvando, setSalvando] = useState(false);

  function selecionarPreset(id: number) {
    const preset = MARCADORES_RAPIDOS.find((m) => m.itemid === id);
    if (!preset) return;
    setItemid(preset.itemid);
    setItemName(preset.item_name);
    setValueuom(preset.valueuom);
    setValuenum(preset.sugestao);
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!hadmId) return;
    const valorNum = Number(valuenum.replace(',', '.'));
    if (Number.isNaN(valorNum)) return;

    setSalvando(true);
    try {
      await onRegistrarExame({
        itemid,
        item_name: itemName.trim() || `Exame ${itemid}`,
        valuenum: valorNum,
        valueuom: valueuom.trim() || 'UNID_NAO_INFORMADA',
      });
      setMostrarForm(false);
    } finally {
      setSalvando(false);
    }
  }

  return (
    <section aria-labelledby="labs-titulo" className="card">
      <div className="section-head">
        <div>
          <h2 id="labs-titulo">Exames Laboratoriais — Spec 1 (FN-04 · FN-05)</h2>
          <p className="hint">
            Consulta indexada em <code>(hadm_id, flag_anormal, charttime DESC)</code> (Regra R4 · 3FN).
          </p>
        </div>
        <div className="head-actions">
          <label className="checkbox-inline">
            <input
              type="checkbox"
              checked={apenasAnormais}
              onChange={(e) => onToggleApenasAnormais(e.target.checked)}
              disabled={!hadmId}
            />
            <span>Somente anormais</span>
          </label>
          <button
            type="button"
            className="btn-secondary"
            onClick={() => setMostrarForm((v) => !v)}
            disabled={!hadmId}
          >
            {mostrarForm ? 'Fechar formulário' : 'Registrar Exame (FN-04)'}
          </button>
        </div>
      </div>

      {mostrarForm && hadmId && (
        <form onSubmit={handleSubmit} className="subpanel form-stack">
          <h3>Novo Resultado Laboratorial (FOR UPDATE · seq_exame)</h3>
          <div className="form-inline">
            <div className="field">
              <label htmlFor="lab-preset">Marcador Clínico (MIMIC-IV)</label>
              <select
                id="lab-preset"
                value={String(itemid)}
                onChange={(e) => selecionarPreset(Number(e.target.value))}
              >
                {MARCADORES_RAPIDOS.map((m) => (
                  <option key={m.itemid} value={String(m.itemid)}>
                    {m.item_name} ({m.itemid})
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="lab-valor">Valor Numérico</label>
              <input
                id="lab-valor"
                type="text"
                inputMode="decimal"
                value={valuenum}
                onChange={(e) => setValuenum(e.target.value)}
                required
              />
            </div>
            <div className="field">
              <label htmlFor="lab-unidade">Unidade</label>
              <input
                id="lab-unidade"
                type="text"
                value={valueuom}
                onChange={(e) => setValueuom(e.target.value)}
                required
              />
            </div>
            <button type="submit" className="btn-primary" disabled={salvando}>
              {salvando ? 'Gravando...' : 'Salvar Exame'}
            </button>
          </div>
        </form>
      )}

      {!hadmId ? (
        <p className="empty-state">Selecione um atendimento para listar os exames laboratoriais.</p>
      ) : carregando ? (
        <p className="hint">Carregando exames do atendimento #{hadmId}...</p>
      ) : (
        <div tabIndex={0} role="region" aria-labelledby="labs-caption" className="table-wrapper">
          <table>
            <caption id="labs-caption">
              Exames do atendimento #{hadmId} ({exames.length} registro(s))
            </caption>
            <thead>
              <tr>
                <th scope="col">Seq</th>
                <th scope="col">Exame (3FN)</th>
                <th scope="col">Resultado</th>
                <th scope="col">Data / Hora</th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {exames.length === 0 ? (
                <tr>
                  <td colSpan={5}>
                    {apenasAnormais
                      ? 'Nenhum exame crítico/anormal encontrado. Desmarque "Somente anormais" para ver todos.'
                      : 'Nenhum exame registrado neste atendimento.'}
                  </td>
                </tr>
              ) : (
                exames.map((ex) => (
                  <tr key={`${ex.seq_exame}-${ex.itemid}`} className={ex.flag_anormal ? 'row-critical' : undefined}>
                    <th scope="row">#{ex.seq_exame}</th>
                    <td>
                      <strong>{ex.item_name}</strong>{' '}
                      <span className="muted-inline">({ex.itemid})</span>
                    </td>
                    <td>
                      <strong>{ex.valuenum !== null ? ex.valuenum : '—'}</strong> {ex.valueuom}
                    </td>
                    <td>{formatarDataHora(ex.charttime)}</td>
                    <td>
                      {ex.flag_anormal ? (
                        <span className="badge badge-danger">ANORMAL</span>
                      ) : (
                        <span className="badge badge-ok">Normal</span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
