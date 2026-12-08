import type {
  Atendimento,
  CarregarEtlResponse,
  CorpoClinicoItem,
  DiretrizClinica,
  EtlAuditLogItem,
  ExamesResponse,
  HealthResponse,
  HistoricoPacienteResponse,
  Medicamento,
  PrescricaoItem,
  PrescricaoResponse,
  RegistrarExameResponse,
  SessaoJunta,
  SessaoJuntaResponse,
  SincronizacaoResponse,
  SituacaoRegistro,
  SofaResponse,
  UnidadeSaude,
} from '../types/api';

const API_BASE = import.meta.env.VITE_API_BASE ?? '';

export class ApiError extends Error {
  status: number;
  regra: string | null;

  constructor(message: string, status: number, regra: string | null = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.regra = regra;
  }
}

async function requestJson<T>(
  path: string,
  init?: RequestInit,
): Promise<{ status: number; data: T }> {
  const resp = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
    ...init,
  });
  const text = await resp.text();
  const data = (text ? JSON.parse(text) : {}) as T;
  return { status: resp.status, data };
}

function extrairMensagemErro(data: unknown, fallback: string): { msg: string; regra: string | null } {
  if (data && typeof data === 'object') {
    const obj = data as Record<string, unknown>;
    if (typeof obj.erro === 'string' && obj.erro.trim()) {
      return {
        msg: obj.erro,
        regra: typeof obj.regra === 'string' ? obj.regra : null,
      };
    }
    if (typeof obj.detail === 'string' && obj.detail.trim()) {
      return { msg: obj.detail, regra: null };
    }
    if (Array.isArray(obj.detail) && obj.detail.length > 0) {
      const primeiro = obj.detail[0] as Record<string, unknown>;
      if (typeof primeiro?.msg === 'string') {
        return { msg: primeiro.msg, regra: null };
      }
    }
  }
  return { msg: fallback, regra: null };
}

async function requestStrict<T>(path: string, init?: RequestInit, fallback = 'Erro na API.'): Promise<T> {
  const { status, data } = await requestJson<T>(path, init);
  if (status >= 400) {
    const { msg, regra } = extrairMensagemErro(data, fallback);
    throw new ApiError(msg, status, regra);
  }
  return data;
}

export async function getHealth(): Promise<HealthResponse> {
  return requestStrict<HealthResponse>('/health', undefined, 'API indisponível.');
}

export async function sincronizarCnes(): Promise<SincronizacaoResponse> {
  return requestStrict<SincronizacaoResponse>(
    '/api/cnes/sincronizar',
    { method: 'POST' },
    'Erro ao sincronizar CNES.',
  );
}

export async function carregarDadosEtl(params?: {
  modo?: 'auto' | 'web' | 'local' | 'demo';
  baixar_fontes?: boolean;
}): Promise<CarregarEtlResponse> {
  return requestStrict<CarregarEtlResponse>(
    '/api/etl/carregar',
    {
      method: 'POST',
      body: JSON.stringify({
        modo: params?.modo ?? 'auto',
        baixar_fontes: params?.baixar_fontes ?? false,
      }),
    },
    'Erro ao executar pipeline ETL.',
  );
}

export async function listarAuditoriaEtl(
  fonte?: string,
  limite = 50,
): Promise<EtlAuditLogItem[]> {
  const query = new URLSearchParams({ limite: String(limite) });
  if (fonte) query.set('fonte', fonte);
  const res = await requestStrict<{ registros: EtlAuditLogItem[] }>(
    `/api/etl/auditoria?${query.toString()}`,
    undefined,
    'Erro ao consultar auditoria ETL.',
  );
  return res.registros;
}

export async function listarUnidades(limite = 50): Promise<UnidadeSaude[]> {
  const res = await requestStrict<{ unidades: UnidadeSaude[] }>(
    `/api/unidades?limite=${limite}`,
    undefined,
    'Erro ao listar unidades de saúde.',
  );
  return res.unidades;
}

export async function consultarCorpoClinico(params?: {
  crm?: string;
  co_cnes?: string;
  limite?: number;
}): Promise<CorpoClinicoItem[]> {
  const query = new URLSearchParams({ limite: String(params?.limite ?? 50) });
  if (params?.crm) query.set('crm', params.crm);
  if (params?.co_cnes) query.set('co_cnes', params.co_cnes);
  const res = await requestStrict<{ corpo_clinico: CorpoClinicoItem[] }>(
    `/api/corpo-clinico?${query.toString()}`,
    undefined,
    'Erro ao consultar corpo clínico.',
  );
  return res.corpo_clinico;
}

export async function listarAtendimentos(limite = 50): Promise<Atendimento[]> {
  const res = await requestStrict<{ atendimentos: Atendimento[] }>(
    `/api/atendimentos?limite=${limite}`,
    undefined,
    'Erro ao listar atendimentos.',
  );
  return res.atendimentos;
}

export async function abrirAtendimento(payload: {
  subject_id: number;
  crm: string;
  co_cnes: string;
  motivo_admissao: string;
}): Promise<Atendimento> {
  return requestStrict<Atendimento>(
    '/api/atendimentos',
    {
      method: 'POST',
      body: JSON.stringify(payload),
    },
    'Erro ao abrir atendimento clínico.',
  );
}

export async function consultarHistoricoPaciente(
  subjectId: number,
): Promise<HistoricoPacienteResponse> {
  return requestStrict<HistoricoPacienteResponse>(
    `/api/pacientes/${subjectId}/historico`,
    undefined,
    'Erro ao consultar histórico do paciente.',
  );
}

export async function listarExamesCriticos(
  hadmId: number,
  limite = 50,
  apenasAnormais = true,
): Promise<ExamesResponse> {
  const { data } = await requestJson<ExamesResponse>(
    `/api/atendimentos/${hadmId}/exames-criticos?limite=${limite}&apenas_anormais=${apenasAnormais}`,
  );
  return data;
}

export async function registrarExame(
  hadmId: number,
  payload: {
    itemid: number;
    item_name?: string;
    valuenum?: number | null;
    valueuom?: string;
    flag_anormal?: boolean | null;
  },
): Promise<RegistrarExameResponse> {
  return requestStrict<RegistrarExameResponse>(
    `/api/atendimentos/${hadmId}/exames`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    },
    'Erro ao registrar exame clínico.',
  );
}

export async function calcularSofa(hadmId: number): Promise<SofaResponse> {
  return requestStrict<SofaResponse>(
    `/api/atendimentos/${hadmId}/sofa`,
    { method: 'POST' },
    'Erro ao calcular escore SOFA.',
  );
}

export async function listarMedicamentos(
  situacao?: SituacaoRegistro,
  limite = 100,
): Promise<Medicamento[]> {
  const query = new URLSearchParams({ limite: String(limite) });
  if (situacao) query.set('situacao', situacao);
  const res = await requestStrict<{ medicamentos: Medicamento[] }>(
    `/api/medicamentos?${query.toString()}`,
    undefined,
    'Erro ao listar medicamentos ANVISA.',
  );
  return res.medicamentos;
}

export async function listarPrescricoes(
  hadmId: number,
  limite = 50,
): Promise<PrescricaoItem[]> {
  const res = await requestStrict<{ prescricoes: PrescricaoItem[] }>(
    `/api/atendimentos/${hadmId}/prescricoes?limite=${limite}`,
    undefined,
    'Erro ao listar prescrições do atendimento.',
  );
  return res.prescricoes;
}

export async function prescreverMedicamento(
  hadmId: number,
  numRegistro: string,
  posologia: string,
): Promise<PrescricaoResponse> {
  const { data } = await requestJson<PrescricaoResponse>(
    `/api/atendimentos/${hadmId}/prescrever`,
    {
      method: 'POST',
      body: JSON.stringify({ num_registro: numRegistro, posologia }),
    },
  );
  return data;
}

export async function convocarJunta(
  hadmId: number,
  hipoteseAssistente: string,
  agentesIds?: number[],
): Promise<SessaoJuntaResponse> {
  return requestStrict<SessaoJuntaResponse>(
    `/api/atendimentos/${hadmId}/junta`,
    {
      method: 'POST',
      body: JSON.stringify({
        hipotese_assistente: hipoteseAssistente,
        agentes_ids: agentesIds && agentesIds.length >= 2 ? agentesIds : undefined,
      }),
    },
    'Erro ao convocar Junta Médica Multiagente.',
  );
}

export async function listarJuntasAtendimento(
  hadmId: number,
  limite = 50,
): Promise<SessaoJunta[]> {
  const res = await requestStrict<{ sessoes: SessaoJunta[] }>(
    `/api/atendimentos/${hadmId}/juntas?limite=${limite}`,
    undefined,
    'Erro ao listar sessões da junta.',
  );
  return res.sessoes;
}

export async function consultarDeliberacoesJunta(
  idSessao: number,
): Promise<SessaoJuntaResponse> {
  return requestStrict<SessaoJuntaResponse>(
    `/api/juntas/${idSessao}`,
    undefined,
    'Erro ao consultar deliberações da junta.',
  );
}

export async function validarSessaoJunta(
  idSessao: number,
  validadoPorCrm?: string,
  observacao?: string,
): Promise<SessaoJunta> {
  return requestStrict<SessaoJunta>(
    `/api/juntas/${idSessao}/validar`,
    {
      method: 'POST',
      body: JSON.stringify({
        validado_por_crm: validadoPorCrm || undefined,
        observacao: observacao || undefined,
      }),
    },
    'Erro ao validar sessão da junta.',
  );
}

export async function buscarDiretrizes(termo = ''): Promise<DiretrizClinica[]> {
  const query = new URLSearchParams();
  if (termo.trim()) query.set('termo', termo.trim());
  const suffix = query.toString() ? `?${query.toString()}` : '';
  const res = await requestStrict<{ diretrizes: DiretrizClinica[] }>(
    `/api/diretrizes${suffix}`,
    undefined,
    'Erro ao buscar diretrizes CONITEC.',
  );
  return res.diretrizes;
}
