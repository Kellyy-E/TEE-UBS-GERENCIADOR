// Tipagens espelhando exatamente os Schemas Pydantic dos 4 microsserviços atuais:
// ms-ubs (:8002), ms-gestao (:8001), ms-saude (:8003) e ms-agenda (:8004)

export type RoleGestao = 'ADMIN' | 'FUNCIONARIO_UBS' | 'PROFISSIONAL_SAUDE';

export type ModuloAPS = 'ESF' | 'EMULTI';

export type EspecialidadeSaude =
  | 'MEDICINA'
  | 'ENFERMAGEM'
  | 'ODONTOLOGIA'
  | 'PSICOLOGIA'
  | 'NUTRICAO';

export type ClassificacaoAgenda =
  | 'LIVRE'
  | 'GESTANTE'
  | 'DOENCA_CRONICA'
  | 'CRIANCA'
  | 'PUERPERA';

export type StatusAgenda =
  | 'RASCUNHO'
  | 'AGENDA_ABERTA'
  | 'CANCELADA_PARCIALMENTE'
  | 'CANCELADA_TOTALMENTE'
  | 'ENCERRADA';

export type RecorrenciaAgenda = 'UNICA' | 'SEMANAL' | 'QUINZENAL' | 'MENSAL';

export type StatusTurno = 'ATIVO' | 'CANCELADO';

export type DiaSemana = 'DOM' | 'SEG' | 'TER' | 'QUA' | 'QUI' | 'SEX' | 'SAB';

export const MAPA_MODULO_POR_ESPECIALIDADE: Record<EspecialidadeSaude, ModuloAPS> = {
  MEDICINA: 'ESF',
  ENFERMAGEM: 'ESF',
  ODONTOLOGIA: 'ESF',
  PSICOLOGIA: 'EMULTI',
  NUTRICAO: 'EMULTI',
};

export const LABELS_ESPECIALIDADE: Record<EspecialidadeSaude, string> = {
  MEDICINA: 'Clínica Médica',
  ENFERMAGEM: 'Enfermagem',
  ODONTOLOGIA: 'Odontologia',
  PSICOLOGIA: 'Psicologia',
  NUTRICAO: 'Nutrição',
};

export const LABELS_CLASSIFICACAO: Record<ClassificacaoAgenda, string> = {
  LIVRE: 'Público Geral (Livre)',
  GESTANTE: 'Gestante',
  DOENCA_CRONICA: 'Doença Crônica',
  CRIANCA: 'Criança',
  PUERPERA: 'Puérpera',
};

// ==========================================
// 1. ms-ubs (/api/v1/ubs)
// ==========================================
export interface UBSResponse {
  id: string;
  cnes: string;
  nome: string;
  endereco: string;
  bairro: string;
  cidade: string;
  uf: string;
  telefone?: string;
  horario_funcionamento: string;
  ativa: boolean;
  created_at: string;
  updated_at: string;
}

// ==========================================
// 2. ms-gestao (/api/v1/auth e /api/v1/gestao)
// ==========================================
export interface ProfissionalGestaoResponse {
  id: string;
  nome: string;
  email: string;
  cpf: string;
  role: RoleGestao;
  ubs_id?: string | null;
  ativo: boolean;
  created_at: string;
  updated_at: string;
}

// ==========================================
// 3. ms-saude (/api/v1/saude)
// ==========================================
export interface ProfissionalSaudeResponse {
  id: string;
  ubs_id: string;
  nome: string;
  email: string;
  cpf: string;
  registro_conselho: string;
  modulo: ModuloAPS;
  especialidade: EspecialidadeSaude;
  ativo: boolean;
  cadastrado_por_id: string;
  created_at: string;
  updated_at: string;
}

// ==========================================
// 4. ms-agenda (/api/v1/agendas)
// ==========================================
export interface TurnoResponse {
  id: string;
  data_turno: string;
  horario_inicio: string;
  horario_fim: string;
  vagas_totais: number;
  vagas_disponiveis: number;
  status: StatusTurno;
  motivo_cancelamento?: string | null;
}

export interface AgendaResponse {
  id: string;
  ubs_id: string;
  profissional_saude_id: string;
  modulo: ModuloAPS;
  especialidade: EspecialidadeSaude;
  classificacao: ClassificacaoAgenda;
  status: StatusAgenda;
  data_inicio: string;
  data_fim: string;
  dias_atendimento: DiaSemana[];
  horario_inicio: string;
  horario_fim: string;
  duracao_agenda_minutos: number;
  recorrencia: RecorrenciaAgenda;
  quantidade_vagas: number;
  criado_por_funcionario_id: string;
  cancelado_por_funcionario_id?: string | null;
  motivo_cancelamento?: string | null;
  orientacao_pec?: string | null;
  created_at: string;
  turnos: TurnoResponse[];
}
