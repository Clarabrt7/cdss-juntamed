import { useState } from 'react';
import type {
  CarregarEtlResponse,
  EtlAuditLogItem,
  HealthResponse,
  UnidadeSaude,
} from '../types/api';

interface DataGovernancePanelProps {
  health: HealthResponse | null;
  unidades: UnidadeSaude[];
  auditoria: EtlAuditLogItem[];
  totais: {
    unidades: number;
    medicos: number;
    atendimentos: number;
    medicamentos: number;
  };
  executandoEtl: boolean;
  ultimoResultadoEtl: CarregarEtlResponse | null;
  onSincronizarCnes: () => Promise<void>;
  onCarregarEtlCompleto: (modo: 'auto' | 'demo' | 'web') => Promise<void>;
  onFiltrarAuditoria: (fonte?: string) => Promise<void>;
}

function formatarDataHora(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });
}

export function DataGovernancePanel({
  health,
  unidades,
  auditoria,
  totais,
  executandoEtl,
  ultimoResultadoEtl,
  onSincronizarCnes,
  onCarregarEtlCompleto,
  onFiltrarAuditoria,
}: DataGovernancePanelProps) {
  const [modoEtl, setModoEtl] = useState<'auto' | 'demo' | 'web'>('auto');
  const [filtroFonte, setFiltroFonte] = useState<string>('');

  return (
    <div className="stack">
      <section aria-labelledby="gov-titulo" className="card">
        <div className="section-head">
          <div>
            <h2 id="gov-titulo">Governança de Dados e Pipeline ETL em Duplo Estágio</h2>
            <p className="hint">
              Orquestração idempotente das fontes públicas (<strong>CNES</strong>, <strong>ANVISA</strong> e{' '}
              <strong>MIMIC-IV Demo</strong>) passando por tabelas <code>stg_*</code> e auditoria{' '}
              <code>etl_audit_log</code> no PostgreSQL ({health?.db_backend ?? 'offline'}).
            </p>
          </div>
        </div>

        <div className="kpi-grid">
          <div className="kpi-card">
            <span className="meta-label">Unidades CNES</span>
            <strong>{totais.unidades}</strong>
          </div>
          <div className="kpi-card">
            <span className="meta-label">Lotações Corpo Clínico</span>
            <strong>{totais.medicos}</strong>
          </div>
          <div className="kpi-card">
            <span className="meta-label">Atendimentos MIMIC-IV</span>
            <strong>{totais.atendimentos}</strong>
          </div>
          <div className="kpi-card">
            <span className="meta-label">Medicamentos ANVISA</span>
            <strong>{totais.medicamentos}</strong>
          </div>
        </div>

        <div className="form-inline etl-controls">
          <div className="field">
            <label htmlFor="modo-etl">Modo da Carga ETL</label>
            <select
              id="modo-etl"
              value={modoEtl}
              onChange={(e) => setModoEtl(e.target.value as 'auto' | 'demo' | 'web')}
              disabled={executandoEtl}
            >
              <option value="auto">Auto (CNES Web + CSV local ou amostra oficial)</option>
              <option value="demo">Demo Offline Rápida (reprodutível sem internet)</option>
              <option value="web">Web (prioriza APIs públicas)</option>
            </select>
          </div>
          <button
            type="button"
            className="btn-primary"
            disabled={executandoEtl}
            onClick={() => onCarregarEtlCompleto(modoEtl)}
          >
            {executandoEtl ? 'Executando ETL...' : 'Executar Carga ETL Completa'}
          </button>
          <button
            type="button"
            className="btn-secondary"
            disabled={executandoEtl}
            onClick={onSincronizarCnes}
          >
            Sincronizar Apenas CNES
          </button>
        </div>

        {ultimoResultadoEtl && (
          <div role="status" aria-live="polite" className="alert-box alert-ok">
            <strong>Carga ETL concluída (modo: {ultimoResultadoEtl.modo})</strong>
            <p>
              CNES: {ultimoResultadoEtl.cnes.promovidos} promovidos ({ultimoResultadoEtl.cnes.rejeitados}{' '}
              rejeições) · ANVISA: {ultimoResultadoEtl.anvisa.promovidos} promovidos (
              {ultimoResultadoEtl.anvisa.rejeitados} rejeições) · MIMIC-IV:{' '}
              {ultimoResultadoEtl.mimic.promovidos} promovidos ({ultimoResultadoEtl.mimic.rejeitados}{' '}
              rejeições) · SOFA recalculado em {ultimoResultadoEtl.sofa_recalculados} atendimento(s).
            </p>
          </div>
        )}
      </section>

      <section aria-labelledby="unidades-titulo" className="card">
        <h2 id="unidades-titulo">Unidades de Saúde Carregadas (OpenDataSUS / CNES)</h2>
        <div tabIndex={0} role="region" aria-labelledby="unidades-caption" className="table-wrapper">
          <table>
            <caption id="unidades-caption">Estabelecimentos ativos em unidade_saude</caption>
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
                  <td colSpan={3}>Nenhuma unidade carregada ainda.</td>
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

      <section aria-labelledby="audit-titulo" className="card">
        <div className="section-head">
          <div>
            <h2 id="audit-titulo">Auditoria de Rejeições ETL (etl_audit_log)</h2>
            <p className="hint">
              Registros inconsistentes isolados durante o staging sem interromper a carga principal.
            </p>
          </div>
          <div className="field">
            <label htmlFor="filtro-fonte-audit">Filtrar fonte</label>
            <select
              id="filtro-fonte-audit"
              value={filtroFonte}
              onChange={(e) => {
                const f = e.target.value;
                setFiltroFonte(f);
                onFiltrarAuditoria(f || undefined);
              }}
            >
              <option value="">Todas as fontes</option>
              <option value="CNES">CNES</option>
              <option value="ANVISA">ANVISA</option>
              <option value="MIMIC-IV">MIMIC-IV</option>
            </select>
          </div>
        </div>

        <div tabIndex={0} role="region" aria-labelledby="audit-caption" className="table-wrapper">
          <table>
            <caption id="audit-caption">Trilha de auditoria ({auditoria.length} registro(s))</caption>
            <thead>
              <tr>
                <th scope="col">ID</th>
                <th scope="col">Data / Hora</th>
                <th scope="col">Fonte</th>
                <th scope="col">Motivo da Rejeição</th>
                <th scope="col">Registro Bruto</th>
              </tr>
            </thead>
            <tbody>
              {auditoria.length === 0 ? (
                <tr>
                  <td colSpan={5}>Nenhuma rejeição registrada em etl_audit_log para o filtro atual.</td>
                </tr>
              ) : (
                auditoria.map((item) => (
                  <tr key={item.id_log}>
                    <th scope="row">#{item.id_log}</th>
                    <td>{formatarDataHora(item.data_hora)}</td>
                    <td>
                      <span className="badge badge-neutral">{item.fonte}</span>
                    </td>
                    <td>{item.motivo_rejeicao}</td>
                    <td className="mono-cell">{item.registro_bruto}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
