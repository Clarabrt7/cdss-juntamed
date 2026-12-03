import type {
  ExamesResponse,
  HealthResponse,
  PrescricaoResponse,
  SincronizacaoResponse,
  UnidadeSaude,
} from '../types/api';

const API_BASE = import.meta.env.VITE_API_BASE ?? '';

async function requestJson<T>(path: string, init?: RequestInit): Promise<{ status: number; data: T }> {
  const resp = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
    ...init,
  });
  const data = (await resp.json()) as T;
  return { status: resp.status, data };
}

export async function getHealth(): Promise<HealthResponse> {
  const { data } = await requestJson<HealthResponse>('/health');
  return data;
}

export async function sincronizarCnes(): Promise<SincronizacaoResponse> {
  const { status, data } = await requestJson<SincronizacaoResponse & { erro?: string }>(
    '/api/cnes/sincronizar',
    { method: 'POST' },
  );
  if (status >= 400) {
    throw new Error(data.erro ?? 'Erro ao sincronizar CNES.');
  }
  return data;
}

export async function listarUnidades(limite = 10): Promise<UnidadeSaude[]> {
  const { data } = await requestJson<{ unidades: UnidadeSaude[] }>(`/api/unidades?limite=${limite}`);
  return data.unidades;
}

export async function listarExamesCriticos(hadmId: number, limite = 20): Promise<ExamesResponse> {
  const { data } = await requestJson<ExamesResponse>(
    `/api/atendimentos/${hadmId}/exames-criticos?limite=${limite}`,
  );
  return data;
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
  hipotese: string,
): Promise<{ status: number; payload: Record<string, unknown> }> {
  const { status, data } = await requestJson<Record<string, unknown>>(
    `/api/atendimentos/${hadmId}/junta`,
    {
      method: 'POST',
      body: JSON.stringify({ hipotese }),
    },
  );
  return { status, payload: data };
}
