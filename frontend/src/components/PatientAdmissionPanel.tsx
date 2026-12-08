import { useState, type FormEvent } from 'react';
import type { Atendimento, CorpoClinicoItem, HistoricoPacienteResponse } from '../types/api';

interface PatientAdmissionPanelProps {
  atendimentos: Atendimento[];
  atendimentoAtivo: Atendimento | null;
  historico: HistoricoPacienteResponse | null;
  clinicoAtivo: CorpoClinicoItem | null;
  carregandoHistorico: boolean;
  onSelecionarAtendimento: (hadmId: number) => void;
  onAbrirAtendimento: (payload: {
    subject_id: number;
    crm: string;
    co_cnes: string;
    motivo_admissao: string;
  }) => Promise<void>;
}

function formatarDataHora(iso: string | null): string {
  if (!iso) return 'Em aberto (UTI)';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });
}

export function PatientAdmissionPanel({
  atendimentos,
  atendimentoAtivo,
  historico,
  clinicoAtivo,
  carregandoHistorico,
  onSelecionarAtendimento,
  onAbrirAtendimento,
}: PatientAdmissionPanelProps) {
  const [mostrarFormNovo, setMostrarFormNovo] = useState(false);
  const [subjectIdNovo, setSubjectIdNovo] = useState('');
  const [motivoNovo, setMotivoNovo] = useState('SUSPEITA DE SEPSE E MONITORAMENTO INTENSIVO');
  const [salvandoNovo, setSalvandoNovo] = useState(false);

  async function handleSubmitNovo(e: FormEvent) {
    e.preventDefault();
    if (!clinicoAtivo) return;
    const sid = Number(subjectIdNovo || atendimentoAtivo?.subject_id || 0);
    if (!Number.isInteger(sid) || sid <= 0) return;

    setSalvandoNovo(true);
    try {
      await onAbrirAtendimento({
        subject_id: sid,
        crm: clinicoAtivo.crm,
        co_cnes: clinicoAtivo.co_cnes,
        motivo_admissao: motivoNovo.trim(),
      });
      setMostrarFormNovo(false);
      setSubjectIdNovo('');
    } finally {
      setSalvandoNovo(false);
    }
  }

  return (
    <section aria-labelledby="paciente-titulo" className="card">
      <div className="section-head">
        <div>
          <h2 id="paciente-titulo">Atendimento e Ficha do Paciente (FN-02 · FN-03)</h2>
          <p className="hint">
            Selecione um atendimento ativo ou abra uma nova internação respeitando a lotação CNES (R1–R3).
          </p>
        </div>
        <button
          type="button"
          className="btn-secondary"
          onClick={() => {
            if (!subjectIdNovo && atendimentoAtivo) {
              setSubjectIdNovo(String(atendimentoAtivo.subject_id));
            }
            setMostrarFormNovo((v) => !v);
          }}
          disabled={!clinicoAtivo}
        >
          {mostrarFormNovo ? 'Cancelar' : 'Abrir Atendimento (FN-02)'}
        </button>
      </div>

      <div className="field">
        <label htmlFor="seletor-atendimento">Atendimento Hospitalar (hadm_id)</label>
        <select
          id="seletor-atendimento"
          value={atendimentoAtivo ? String(atendimentoAtivo.hadm_id) : ''}
          onChange={(e) => {
            const id = Number(e.target.value);
            if (Number.isInteger(id) && id > 0) onSelecionarAtendimento(id);
          }}
          disabled={atendimentos.length === 0}
        >
          {atendimentos.length === 0 ? (
            <option value="">Nenhum atendimento carregado — execute a Carga ETL</option>
          ) : (
            atendimentos.map((a) => (
              <option key={a.hadm_id} value={String(a.hadm_id)}>
                #{a.hadm_id} · Paciente {a.subject_id} · SOFA {a.escore_sofa} — {a.motivo_admissao}
              </option>
            ))
          )}
        </select>
      </div>

      {mostrarFormNovo && clinicoAtivo && (
        <form onSubmit={handleSubmitNovo} className="subpanel form-stack">
          <h3>Nova Admissão Hospitalar (FN-02)</h3>
          <p className="hint">
            Responsável: <strong>{clinicoAtivo.nome_medico}</strong> ({clinicoAtivo.crm}) · Unidade{' '}
            <strong>{clinicoAtivo.co_cnes}</strong>.
          </p>
          <div className="form-inline">
            <div className="field">
              <label htmlFor="novo-subject-id">ID do Paciente (subject_id)</label>
              <input
                id="novo-subject-id"
                type="number"
                min={1}
                value={subjectIdNovo}
                onChange={(e) => setSubjectIdNovo(e.target.value)}
                required
              />
            </div>
            <div className="field grow">
              <label htmlFor="novo-motivo">Motivo da Admissão</label>
              <input
                id="novo-motivo"
                type="text"
                minLength={5}
                maxLength={500}
                value={motivoNovo}
                onChange={(e) => setMotivoNovo(e.target.value)}
                required
              />
            </div>
            <button type="submit" className="btn-primary" disabled={salvandoNovo}>
              {salvandoNovo ? 'Gravando...' : 'Confirmar Admissão'}
            </button>
          </div>
        </form>
      )}

      {carregandoHistorico && <p className="hint">Carregando histórico e alergias do paciente...</p>}

      {atendimentoAtivo && historico && (
        <div className="patient-details">
          <div className="patient-meta-grid">
            <div className="meta-box">
              <span className="meta-label">Paciente (subject_id)</span>
              <strong>#{historico.paciente.subject_id}</strong>
            </div>
            <div className="meta-box">
              <span className="meta-label">Idade / Gênero</span>
              <strong>
                {historico.paciente.idade} anos · {historico.paciente.genero}
              </strong>
            </div>
            <div className="meta-box">
              <span className="meta-label">Admissão Atual</span>
              <strong>{formatarDataHora(atendimentoAtivo.admittime)}</strong>
            </div>
            <div className="meta-box">
              <span className="meta-label">Médico / CNES</span>
              <strong>
                {atendimentoAtivo.crm} · {atendimentoAtivo.co_cnes}
              </strong>
            </div>
          </div>

          <div className="allergy-strip" aria-label="Alergias registradas do paciente">
            <span className="meta-label">Alergias (1FN · paciente_alergia):</span>
            {historico.alergias.length === 0 ? (
              <span className="badge badge-ok">Sem alergias registradas</span>
            ) : (
              <div className="badge-list">
                {historico.alergias.map((alergia) => (
                  <span key={alergia} className="badge badge-danger">
                    ⚠ {alergia}
                  </span>
                ))}
              </div>
            )}
          </div>

          {historico.atendimentos.length > 0 && (
            <div tabIndex={0} role="region" aria-labelledby="hist-atd-cap" className="table-wrapper">
              <table>
                <caption id="hist-atd-cap">
                  Histórico de internações do paciente #{historico.paciente.subject_id} (FN-03)
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Atendimento</th>
                    <th scope="col">Admissão</th>
                    <th scope="col">Alta / Permanência</th>
                    <th scope="col">SOFA</th>
                    <th scope="col">Motivo</th>
                  </tr>
                </thead>
                <tbody>
                  {historico.atendimentos.map((item) => (
                    <tr
                      key={item.hadm_id}
                      className={item.hadm_id === atendimentoAtivo.hadm_id ? 'row-active' : undefined}
                    >
                      <th scope="row">#{item.hadm_id}</th>
                      <td>{formatarDataHora(item.admittime)}</td>
                      <td>
                        {item.dischtime
                          ? `${formatarDataHora(item.dischtime)} (${item.tempo_permanencia_horas ?? 0}h)`
                          : 'Internado'}
                      </td>
                      <td>{item.escore_sofa}</td>
                      <td>{item.motivo_admissao}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
