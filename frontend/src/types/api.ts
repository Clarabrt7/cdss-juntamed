export interface HealthResponse {
  status: string;
  db_backend: string;
}

export interface UnidadeSaude {
  co_cnes: string;
  no_fantasia: string;
  codigo_municipio: string | null;
}

export interface SincronizacaoResponse {
  unidades_salvas: number;
  rejeitadas: number;
}

export interface ExameCritico {
  seq_exame: number;
  itemid: number;
  item_name: string;
  valuenum: number | null;
  valueuom: string;
  charttime: string;
  flag_anormal: number | boolean;
}

export interface ExamesResponse {
  ok: boolean;
  exames?: ExameCritico[];
  erro?: string;
}

export interface PrescricaoResponse {
  ok: boolean;
  status_prescricao?: string;
  alerta_renal?: boolean;
  creatinina?: number | null;
  nome_produto?: string | null;
  categoria_risco_renal?: 'BAIXO' | 'MODERADO' | 'ALTO' | null;
  mensagem_orientativa?: string | null;
  erro?: string;
  regra?: string | null;
}
