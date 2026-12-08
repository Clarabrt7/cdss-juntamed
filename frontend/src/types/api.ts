export type CategoriaRiscoRenal = 'BAIXO' | 'MODERADO' | 'ALTO';
export type SituacaoRegistro = 'VALIDO' | 'INATIVO' | 'CANCELADO';
export type RiscoDetectado = 'BAIXO' | 'MODERADO' | 'ALTO' | 'CRITICO';
export type StatusSessao =
  | 'EM_ANALISE'
  | 'CONCLUIDA'
  | 'REQUER_VALIDACAO_MEDICA'
  | 'VALIDADA_MEDICO'
  | 'REQUER_REVISAO';

export interface HealthResponse {
  status: string;
  db_backend: string;
}

export interface UnidadeSaude {
  co_cnes: string;
  no_fantasia: string;
  codigo_municipio: string | null;
}

export interface CorpoClinicoItem {
  crm: string;
  nome_medico: string;
  especialidade: string;
  co_cnes: string;
  no_fantasia: string;
  codigo_municipio: string | null;
}

export interface SincronizacaoResponse {
  unidades_salvas: number;
  rejeitadas: number;
  medicos_salvos?: number;
  lotacoes_salvas?: number;
}

export interface Paciente {
  subject_id: number;
  idade: number;
  genero: string;
}

export interface Atendimento {
  hadm_id: number;
  subject_id: number;
  crm: string;
  co_cnes: string;
  admittime: string;
  dischtime: string | null;
  motivo_admissao: string;
  escore_sofa: number;
  tempo_permanencia_horas?: number | null;
}

export interface HistoricoPacienteResponse {
  paciente: Paciente;
  alergias: string[];
  atendimentos: Atendimento[];
}

export interface ExameCritico {
  seq_exame: number;
  itemid: number;
  item_name: string;
  valuenum: number | null;
  valueuom: string;
  charttime: string;
  flag_anormal: boolean;
}

export interface ExamesResponse {
  ok: boolean;
  exames?: ExameCritico[];
  erro?: string;
  regra?: string | null;
}

export interface RegistrarExameResponse {
  hadm_id: number;
  seq_exame: number;
  flag_anormal: boolean;
}

export interface SofaResponse {
  hadm_id: number;
  escore_sofa: number;
  risco?: RiscoDetectado | null;
  subescores: Record<string, number>;
}

export interface Medicamento {
  num_registro: string;
  nome_produto: string;
  categoria_risco_renal: CategoriaRiscoRenal;
  situacao_registro: SituacaoRegistro;
}

export interface PrescricaoItem {
  hadm_id: number;
  num_registro: string;
  data_prescricao: string;
  posologia: string;
  alerta_renal: boolean;
}

export interface PrescricaoResponse {
  ok: boolean;
  status_prescricao?: string;
  alerta_renal?: boolean;
  creatinina?: number | null;
  nome_produto?: string | null;
  categoria_risco_renal?: CategoriaRiscoRenal | null;
  mensagem_orientativa?: string | null;
  erro?: string;
  regra?: string | null;
}

export interface DiretrizClinica {
  id_diretriz: number;
  titulo_protocolo: string;
  url_protocolo: string;
}

export interface ParecerDetalhadoItem {
  num_parecer: number;
  id_agente?: number | null;
  nome_agente: string;
  tipo_agente: string;
  hipotese_diagnostica: string;
  risco_detectado: RiscoDetectado;
  texto_parecer: string;
  diretrizes: DiretrizClinica[];
}

export interface SessaoJunta {
  id_sessao: number;
  hadm_id: number;
  data_hora_abertura: string;
  status_sessao: StatusSessao;
  indice_discordancia: number;
}

export interface SessaoJuntaResponse {
  sessao: SessaoJunta;
  alerta_vies_ancoragem: boolean;
  pareceres: ParecerDetalhadoItem[];
  modo_ia?: string | null;
}

export interface EtlAuditLogItem {
  id_log: number;
  data_hora: string;
  fonte: string;
  registro_bruto: string;
  motivo_rejeicao: string;
}

export interface EtapaEtlResumo {
  fonte: string;
  staging_inseridos: number;
  promovidos: number;
  rejeitados: number;
  detalhes?: Record<string, unknown> | null;
}

export interface CarregarEtlResponse {
  modo: string;
  cnes: EtapaEtlResumo;
  anvisa: EtapaEtlResumo;
  mimic: EtapaEtlResumo;
  sofa_recalculados: number;
  total_rejeicoes: number;
}
