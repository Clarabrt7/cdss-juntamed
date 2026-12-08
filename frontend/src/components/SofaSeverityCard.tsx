import type { RiscoDetectado, SofaResponse } from '../types/api';

interface SofaSeverityCardProps {
  hadmId: number | null;
  escoreAtual: number;
  detalheSofa: SofaResponse | null;
  calculando: boolean;
  onRecalcular: () => void;
}

function classificarRisco(escore: number): RiscoDetectado {
  if (escore >= 15) return 'CRITICO';
  if (escore >= 10) return 'ALTO';
  if (escore >= 6) return 'MODERADO';
  return 'BAIXO';
}

const ROTULOS_SUBESCORES: Record<string, string> = {
  renal_creatinina: 'Renal (Creatinina)',
  coagulacao_plaquetas: 'Coagulação (Plaquetas)',
  hepatico_bilirrubina: 'Hepático (Bilirrubina)',
  complementar_lactato: 'Perfusão (Lactato)',
  complementar_leucocitos: 'Inflamatório (Leucócitos)',
};

export function SofaSeverityCard({
  hadmId,
  escoreAtual,
  detalheSofa,
  calculando,
  onRecalcular,
}: SofaSeverityCardProps) {
  const escore = detalheSofa?.hadm_id === hadmId ? detalheSofa.escore_sofa : escoreAtual;
  const risco =
    (detalheSofa?.hadm_id === hadmId ? detalheSofa.risco : null) ?? classificarRisco(escore);
  const percentual = Math.min(100, Math.round((escore / 24) * 100));
  const subescores =
    detalheSofa?.hadm_id === hadmId ? Object.entries(detalheSofa.subescores ?? {}) : [];

  return (
    <section aria-labelledby="sofa-titulo" className="card">
      <div className="section-head">
        <div>
          <h2 id="sofa-titulo">Gravidade Clínica — Escore SOFA (FN-10)</h2>
          <p className="hint">Cálculo determinístico (0–24) pelos marcadores laboratoriais mais recentes.</p>
        </div>
        <button
          type="button"
          className="btn-secondary"
          onClick={onRecalcular}
          disabled={!hadmId || calculando}
        >
          {calculando ? 'Calculando...' : 'Recalcular SOFA'}
        </button>
      </div>

      {!hadmId ? (
        <p className="empty-state">Selecione um atendimento para visualizar e calcular o escore SOFA.</p>
      ) : (
        <div className="sofa-body">
          <div className="sofa-metric-row">
            <div className="sofa-score" aria-label={`Escore SOFA ${escore} de 24`}>
              <span className="sofa-value">{escore}</span>
              <span className="sofa-max">/ 24</span>
            </div>
            <span className={`badge badge-risk-${risco.toLowerCase()}`}>Risco {risco}</span>
          </div>

          <div
            className="meter-track"
            role="progressbar"
            aria-label="Indicador proporcional do escore SOFA"
            aria-valuenow={escore}
            aria-valuemin={0}
            aria-valuemax={24}
          >
            <div
              className={`meter-fill meter-risk-${risco.toLowerCase()}`}
              style={{ width: `${Math.max(4, percentual)}%` }}
            />
          </div>

          {subescores.length > 0 && (
            <dl className="subscores-grid">
              {subescores.map(([chave, pts]) => (
                <div key={chave} className="subscore-item">
                  <dt>{ROTULOS_SUBESCORES[chave] ?? chave}</dt>
                  <dd>{pts} pt(s)</dd>
                </div>
              ))}
            </dl>
          )}
        </div>
      )}
    </section>
  );
}
