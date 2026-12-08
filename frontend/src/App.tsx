import { useCallback, useEffect, useMemo, useState } from 'react';
import { ArchitectureDiagram } from './components/ArchitectureDiagram';
import { ClinicianContextBar } from './components/ClinicianContextBar';
import { CriticalLabsPanel } from './components/CriticalLabsPanel';
import { DataGovernancePanel } from './components/DataGovernancePanel';
import { MedicalBoardPanel } from './components/MedicalBoardPanel';
import { PatientAdmissionPanel } from './components/PatientAdmissionPanel';
import { PrescriptionPanel } from './components/PrescriptionPanel';
import { SofaSeverityCard } from './components/SofaSeverityCard';
import {
  abrirAtendimento,
  buscarDiretrizes,
  calcularSofa,
  carregarDadosEtl,
  consultarCorpoClinico,
  consultarDeliberacoesJunta,
  consultarHistoricoPaciente,
  convocarJunta,
  getHealth,
  listarAtendimentos,
  listarAuditoriaEtl,
  listarExamesCriticos,
  listarJuntasAtendimento,
  listarMedicamentos,
  listarPrescricoes,
  listarUnidades,
  prescreverMedicamento,
  registrarExame,
  sincronizarCnes,
  validarSessaoJunta,
} from './services/apiClient';
import type {
  Atendimento,
  CarregarEtlResponse,
  CorpoClinicoItem,
  DiretrizClinica,
  EtlAuditLogItem,
  ExameCritico,
  HealthResponse,
  HistoricoPacienteResponse,
  Medicamento,
  PrescricaoItem,
  PrescricaoResponse,
  SessaoJunta,
  SessaoJuntaResponse,
  SofaResponse,
  UnidadeSaude,
} from './types/api';

type AbaAtiva = 'clinico' | 'junta' | 'governanca' | 'arquitetura';

export function App() {
  const [aba, setAba] = useState<AbaAtiva>('clinico');
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [statusMsg, setStatusMsg] = useState<string>('Conectando à API FastAPI...');
  const [erroMsg, setErroMsg] = useState<string>('');

  // Catálogos e contexto global
  const [unidades, setUnidades] = useState<UnidadeSaude[]>([]);
  const [corpoClinico, setCorpoClinico] = useState<CorpoClinicoItem[]>([]);
  const [clinicoAtivo, setClinicoAtivo] = useState<CorpoClinicoItem | null>(null);
  const [atendimentos, setAtendimentos] = useState<Atendimento[]>([]);
  const [hadmAtivo, setHadmAtivo] = useState<number | null>(null);
  const [medicamentos, setMedicamentos] = useState<Medicamento[]>([]);
  const [diretrizes, setDiretrizes] = useState<DiretrizClinica[]>([]);
  const [auditoria, setAuditoria] = useState<EtlAuditLogItem[]>([]);

  // Dados do atendimento selecionado
  const [historico, setHistorico] = useState<HistoricoPacienteResponse | null>(null);
  const [carregandoHistorico, setCarregandoHistorico] = useState(false);
  const [apenasAnormais, setApenasAnormais] = useState(true);
  const [exames, setExames] = useState<ExameCritico[]>([]);
  const [carregandoExames, setCarregandoExames] = useState(false);
  const [detalheSofa, setDetalheSofa] = useState<SofaResponse | null>(null);
  const [calculandoSofa, setCalculandoSofa] = useState(false);

  // Prescrições
  const [prescricoes, setPrescricoes] = useState<PrescricaoItem[]>([]);
  const [ultimaPrescricao, setUltimaPrescricao] = useState<PrescricaoResponse | null>(null);
  const [prescrevendo, setPrescrevendo] = useState(false);

  // Junta Multiagente
  const [sessoesJunta, setSessoesJunta] = useState<SessaoJunta[]>([]);
  const [sessaoDetalhada, setSessaoDetalhada] = useState<SessaoJuntaResponse | null>(null);
  const [convocandoJunta, setConvocandoJunta] = useState(false);
  const [validandoJunta, setValidandoJunta] = useState(false);

  // ETL
  const [executandoEtl, setExecutandoEtl] = useState(false);
  const [ultimoResultadoEtl, setUltimoResultadoEtl] = useState<CarregarEtlResponse | null>(null);

  const atendimentoAtivo = useMemo(
    () => atendimentos.find((a) => a.hadm_id === hadmAtivo) ?? null,
    [atendimentos, hadmAtivo],
  );

  const aplicarBaseInicial = useCallback(
    (
      h: HealthResponse,
      un: UnidadeSaude[],
      cc: CorpoClinicoItem[],
      atds: Atendimento[],
      meds: Medicamento[],
      dirs: DiretrizClinica[],
      aud: EtlAuditLogItem[],
    ) => {
      setHealth(h);
      setUnidades(un);
      setCorpoClinico(cc);
      setClinicoAtivo((atual) => atual ?? cc[0] ?? null);
      setAtendimentos(atds);
      setHadmAtivo((atual) =>
        atual && atds.some((a) => a.hadm_id === atual) ? atual : atds[0]?.hadm_id ?? null,
      );
      setMedicamentos(meds);
      setDiretrizes(dirs);
      setAuditoria(aud);
      setErroMsg('');
      setStatusMsg(
        atds.length > 0
          ? `Conectado ao ${h.db_backend.toUpperCase()} · ${atds.length} atendimento(s), ${meds.length} medicamento(s) e ${un.length} unidade(s) CNES.`
          : `Conectado ao ${h.db_backend.toUpperCase()}. Banco clínico vazio — execute "Carga ETL Completa" na aba Governança.`,
      );
    },
    [],
  );

  const carregarBaseInicial = useCallback(async () => {
    try {
      const [h, un, cc, atds, meds, dirs, aud] = await Promise.all([
        getHealth(),
        listarUnidades(50),
        consultarCorpoClinico({ limite: 50 }),
        listarAtendimentos(50),
        listarMedicamentos(undefined, 100),
        buscarDiretrizes(''),
        listarAuditoriaEtl(undefined, 50),
      ]);
      aplicarBaseInicial(h, un, cc, atds, meds, dirs, aud);
    } catch {
      setErroMsg('API FastAPI offline. Execute "uv run python run_api.py" na raiz do projeto.');
      setStatusMsg('Sem conexão com o backend.');
    }
  }, [aplicarBaseInicial]);

  useEffect(() => {
    let ativo = true;
    Promise.all([
      getHealth(),
      listarUnidades(50),
      consultarCorpoClinico({ limite: 50 }),
      listarAtendimentos(50),
      listarMedicamentos(undefined, 100),
      buscarDiretrizes(''),
      listarAuditoriaEtl(undefined, 50),
    ])
      .then(([h, un, cc, atds, meds, dirs, aud]) => {
        if (!ativo) return;
        aplicarBaseInicial(h, un, cc, atds, meds, dirs, aud);
      })
      .catch(() => {
        if (!ativo) return;
        setErroMsg('API FastAPI offline. Execute "uv run python run_api.py" na raiz do projeto.');
        setStatusMsg('Sem conexão com o backend.');
      });
    return () => {
      ativo = false;
    };
  }, [aplicarBaseInicial]);

  useEffect(() => {
    if (!atendimentoAtivo) {
      return;
    }
    let ativo = true;
    const { subject_id, hadm_id } = atendimentoAtivo;
    Promise.all([
      consultarHistoricoPaciente(subject_id),
      listarExamesCriticos(hadm_id, 50, apenasAnormais),
      listarPrescricoes(hadm_id, 50),
      listarJuntasAtendimento(hadm_id, 50),
    ])
      .then(([hist, exRes, prescs, juntas]) => {
        if (!ativo) return;
        setHistorico(hist);
        setExames(exRes.ok ? (exRes.exames ?? []) : []);
        setPrescricoes(prescs);
        setSessoesJunta(juntas);
        setCarregandoHistorico(false);
        setCarregandoExames(false);
      })
      .catch((err) => {
        if (!ativo) return;
        setErroMsg(err instanceof Error ? err.message : 'Erro ao carregar dados do atendimento.');
        setCarregandoHistorico(false);
        setCarregandoExames(false);
      });
    return () => {
      ativo = false;
    };
  }, [atendimentoAtivo, apenasAnormais]);

  async function handleAbrirAtendimento(payload: {
    subject_id: number;
    crm: string;
    co_cnes: string;
    motivo_admissao: string;
  }) {
    setErroMsg('');
    try {
      const novo = await abrirAtendimento(payload);
      const lista = await listarAtendimentos(50);
      setAtendimentos(lista);
      setHadmAtivo(novo.hadm_id);
      setStatusMsg(`Atendimento #${novo.hadm_id} aberto para paciente #${novo.subject_id} (FN-02).`);
    } catch (err) {
      setErroMsg(err instanceof Error ? err.message : 'Falha ao abrir atendimento.');
    }
  }

  async function handleRegistrarExame(payload: {
    itemid: number;
    item_name: string;
    valuenum: number;
    valueuom: string;
  }) {
    if (!atendimentoAtivo) return;
    setErroMsg('');
    try {
      const res = await registrarExame(atendimentoAtivo.hadm_id, payload);
      const exRes = await listarExamesCriticos(atendimentoAtivo.hadm_id, 50, apenasAnormais);
      setExames(exRes.ok ? (exRes.exames ?? []) : []);
      setStatusMsg(
        `Exame #${res.seq_exame} registrado (${res.flag_anormal ? 'ANORMAL' : 'normal'}). Recalcule o SOFA para atualizar a gravidade.`,
      );
    } catch (err) {
      setErroMsg(err instanceof Error ? err.message : 'Erro ao registrar exame.');
    }
  }

  async function handleRecalcularSofa() {
    if (!atendimentoAtivo) return;
    setCalculandoSofa(true);
    setErroMsg('');
    try {
      const res = await calcularSofa(atendimentoAtivo.hadm_id);
      setDetalheSofa(res);
      setAtendimentos((lista) =>
        lista.map((a) =>
          a.hadm_id === res.hadm_id ? { ...a, escore_sofa: res.escore_sofa } : a,
        ),
      );
      setStatusMsg(
        `SOFA recalculado para #${res.hadm_id}: ${res.escore_sofa}/24 (risco ${res.risco ?? 'atualizado'}).`,
      );
    } catch (err) {
      setErroMsg(err instanceof Error ? err.message : 'Erro ao recalcular SOFA.');
    } finally {
      setCalculandoSofa(false);
    }
  }

  async function handlePrescrever(numRegistro: string, posologia: string) {
    if (!atendimentoAtivo) return;
    setPrescrevendo(true);
    setErroMsg('');
    try {
      const res = await prescreverMedicamento(atendimentoAtivo.hadm_id, numRegistro, posologia);
      setUltimaPrescricao(res);
      if (res.ok) {
        const lista = await listarPrescricoes(atendimentoAtivo.hadm_id, 50);
        setPrescricoes(lista);
        setStatusMsg(
          res.alerta_renal
            ? `Prescrição gravada com ALERTA RENAL no atendimento #${atendimentoAtivo.hadm_id}.`
            : `Prescrição gravada sem alerta renal no atendimento #${atendimentoAtivo.hadm_id}.`,
        );
      }
    } catch (err) {
      setErroMsg(err instanceof Error ? err.message : 'Erro ao emitir prescrição.');
    } finally {
      setPrescrevendo(false);
    }
  }

  async function handleConvocarJunta(hipotese: string, agentesIds: number[]) {
    if (!atendimentoAtivo) return;
    setConvocandoJunta(true);
    setErroMsg('');
    try {
      const res = await convocarJunta(atendimentoAtivo.hadm_id, hipotese, agentesIds);
      setSessaoDetalhada(res);
      const juntas = await listarJuntasAtendimento(atendimentoAtivo.hadm_id, 50);
      setSessoesJunta(juntas);
      setStatusMsg(
        `Junta #${res.sessao.id_sessao} concluída (${res.pareceres.length} pareceres · discordância ${res.sessao.indice_discordancia.toFixed(1)}%).`,
      );
    } catch (err) {
      setErroMsg(err instanceof Error ? err.message : 'Erro ao convocar Junta Multiagente.');
    } finally {
      setConvocandoJunta(false);
    }
  }

  async function handleInspecionarSessao(idSessao: number) {
    setErroMsg('');
    try {
      const res = await consultarDeliberacoesJunta(idSessao);
      setSessaoDetalhada(res);
    } catch (err) {
      setErroMsg(err instanceof Error ? err.message : 'Erro ao carregar deliberações da sessão.');
    }
  }

  async function handleValidarSessao(idSessao: number, crm?: string, observacao?: string) {
    setValidandoJunta(true);
    setErroMsg('');
    try {
      const atualizada = await validarSessaoJunta(idSessao, crm, observacao);
      setSessaoDetalhada((prev) =>
        prev && prev.sessao.id_sessao === idSessao ? { ...prev, sessao: atualizada } : prev,
      );
      if (atendimentoAtivo) {
        const juntas = await listarJuntasAtendimento(atendimentoAtivo.hadm_id, 50);
        setSessoesJunta(juntas);
      }
      setStatusMsg(`Sessão #${idSessao} validada pelo médico assistente.`);
    } catch (err) {
      setErroMsg(err instanceof Error ? err.message : 'Erro ao validar sessão da junta.');
    } finally {
      setValidandoJunta(false);
    }
  }

  async function handleBuscarDiretrizes(termo: string) {
    setErroMsg('');
    try {
      const lista = await buscarDiretrizes(termo);
      setDiretrizes(lista);
    } catch (err) {
      setErroMsg(err instanceof Error ? err.message : 'Erro ao buscar diretrizes CONITEC.');
    }
  }

  async function handleSincronizarCnes() {
    setExecutandoEtl(true);
    setErroMsg('');
    try {
      const res = await sincronizarCnes();
      await carregarBaseInicial();
      setStatusMsg(
        `CNES sincronizado: ${res.unidades_salvas} unidades, ${res.medicos_salvos ?? 0} médicos (${res.rejeitadas} rejeições).`,
      );
    } catch (err) {
      setErroMsg(err instanceof Error ? err.message : 'Erro ao sincronizar CNES.');
    } finally {
      setExecutandoEtl(false);
    }
  }

  async function handleCarregarEtlCompleto(modo: 'auto' | 'demo' | 'web') {
    setExecutandoEtl(true);
    setErroMsg('');
    try {
      const res = await carregarDadosEtl({ modo, baixar_fontes: false });
      setUltimoResultadoEtl(res);
      await carregarBaseInicial();
      setStatusMsg(
        `Pipeline ETL (${res.modo}) concluído! SOFA recalculado em ${res.sofa_recalculados} atendimento(s) · ${res.total_rejeicoes} rejeição(ões) auditada(s).`,
      );
    } catch (err) {
      setErroMsg(err instanceof Error ? err.message : 'Erro ao executar carga ETL.');
    } finally {
      setExecutandoEtl(false);
    }
  }

  async function handleFiltrarAuditoria(fonte?: string) {
    try {
      const registros = await listarAuditoriaEtl(fonte, 50);
      setAuditoria(registros);
    } catch (err) {
      setErroMsg(err instanceof Error ? err.message : 'Erro ao filtrar auditoria ETL.');
    }
  }

  return (
    <div className="layout">
      <a href="#conteudo-principal" className="skip-link visually-hidden">
        Ir para o conteúdo principal
      </a>

      <header className="topbar">
        <div>
          <h1>CDSS-JuntaMed</h1>
          <p className="subtitle">
            Suporte à Decisão Clínica em UTI · Auditoria Renal · Junta Médica Multiagente (IMD0401 / UFRN)
          </p>
        </div>
        <div className="topbar-right">
          <div className={`health-pill ${health ? 'health-ok' : 'health-off'}`} aria-live="polite">
            {health ? `PostgreSQL ativo · API ${health.status.toUpperCase()}` : 'API offline'}
          </div>
          {atendimentos.length === 0 && health && (
            <button
              type="button"
              className="btn-primary btn-sm"
              disabled={executandoEtl}
              onClick={() => handleCarregarEtlCompleto('auto')}
            >
              {executandoEtl ? 'Carregando...' : 'Carregar Dados Públicos'}
            </button>
          )}
        </div>
      </header>

      <ClinicianContextBar
        corpoClinico={corpoClinico}
        selecionado={clinicoAtivo}
        onSelecionar={setClinicoAtivo}
      />

      <nav aria-label="Navegação principal do painel" className="tabs-bar" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={aba === 'clinico'}
          className={`tab-btn ${aba === 'clinico' ? 'tab-active' : ''}`}
          onClick={() => setAba('clinico')}
        >
          Painel Clínico UTI
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={aba === 'junta'}
          className={`tab-btn ${aba === 'junta' ? 'tab-active' : ''}`}
          onClick={() => setAba('junta')}
        >
          Junta Multiagente (Spec 2)
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={aba === 'governanca'}
          className={`tab-btn ${aba === 'governanca' ? 'tab-active' : ''}`}
          onClick={() => setAba('governanca')}
        >
          Governança &amp; ETL ({auditoria.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={aba === 'arquitetura'}
          className={`tab-btn ${aba === 'arquitetura' ? 'tab-active' : ''}`}
          onClick={() => setAba('arquitetura')}
        >
          Arquitetura
        </button>
      </nav>

      <main id="conteudo-principal" tabIndex={-1} className="stack">
        <div role="status" aria-live="polite" className="status-banner">
          {statusMsg}
        </div>

        {erroMsg && (
          <div role="alert" aria-live="assertive" className="error-banner">
            {erroMsg}
          </div>
        )}

        {aba === 'clinico' && (
          <>
            <div className="clinical-top-grid">
              <PatientAdmissionPanel
                atendimentos={atendimentos}
                atendimentoAtivo={atendimentoAtivo}
                historico={historico}
                clinicoAtivo={clinicoAtivo}
                carregandoHistorico={carregandoHistorico}
                onSelecionarAtendimento={(id) => {
                  setHadmAtivo(id);
                  setDetalheSofa(null);
                  setUltimaPrescricao(null);
                  setSessaoDetalhada(null);
                  setCarregandoHistorico(true);
                  setCarregandoExames(true);
                }}
                onAbrirAtendimento={handleAbrirAtendimento}
              />

              <SofaSeverityCard
                hadmId={atendimentoAtivo?.hadm_id ?? null}
                escoreAtual={atendimentoAtivo?.escore_sofa ?? 0}
                detalheSofa={detalheSofa}
                calculando={calculandoSofa}
                onRecalcular={handleRecalcularSofa}
              />
            </div>

            <CriticalLabsPanel
              hadmId={atendimentoAtivo?.hadm_id ?? null}
              exames={exames}
              apenasAnormais={apenasAnormais}
              carregando={carregandoExames}
              onToggleApenasAnormais={setApenasAnormais}
              onRegistrarExame={handleRegistrarExame}
            />

            <PrescriptionPanel
              hadmId={atendimentoAtivo?.hadm_id ?? null}
              medicamentos={medicamentos}
              prescricoes={prescricoes}
              ultimaResposta={ultimaPrescricao}
              prescrevendo={prescrevendo}
              onPrescrever={handlePrescrever}
            />
          </>
        )}

        {aba === 'junta' && (
          <MedicalBoardPanel
            hadmId={atendimentoAtivo?.hadm_id ?? null}
            clinicoAtivo={clinicoAtivo}
            sessoesAnteriores={sessoesJunta}
            sessaoDetalhada={sessaoDetalhada}
            diretrizes={diretrizes}
            convocando={convocandoJunta}
            validando={validandoJunta}
            onConvocar={handleConvocarJunta}
            onInspecionarSessao={handleInspecionarSessao}
            onValidarSessao={handleValidarSessao}
            onBuscarDiretrizes={handleBuscarDiretrizes}
          />
        )}

        {aba === 'governanca' && (
          <DataGovernancePanel
            health={health}
            unidades={unidades}
            auditoria={auditoria}
            totais={{
              unidades: unidades.length,
              medicos: corpoClinico.length,
              atendimentos: atendimentos.length,
              medicamentos: medicamentos.length,
            }}
            executandoEtl={executandoEtl}
            ultimoResultadoEtl={ultimoResultadoEtl}
            onSincronizarCnes={handleSincronizarCnes}
            onCarregarEtlCompleto={handleCarregarEtlCompleto}
            onFiltrarAuditoria={handleFiltrarAuditoria}
          />
        )}

        {aba === 'arquitetura' && <ArchitectureDiagram />}
      </main>

      <footer className="footer">
        CDSS-JuntaMed · IMD0401 Banco de Dados (UFRN) · PostgreSQL 16 + FastAPI + React/TypeScript
      </footer>
    </div>
  );
}

export default App;
