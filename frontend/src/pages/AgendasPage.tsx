import React, { useState } from 'react';
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  Clock,
  Plus,
  RotateCcw,
  X,
  XCircle,
} from 'lucide-react';
import { ConfirmModal } from '../components/ConfirmModal';
import {
  AgendaResponse,
  ClassificacaoAgenda,
  DiaSemana,
  DuracaoAgenda,
  EspecialidadeSaude,
  LABELS_CLASSIFICACAO,
  LABELS_ESPECIALIDADE,
  MAPA_MODULO_POR_ESPECIALIDADE,
  ProfissionalSaudeResponse,
  UBSResponse,
} from '../types/backend';

interface AgendasPageProps {
  ubsAtual?: UBSResponse;
  agendas: AgendaResponse[];
  profissionais: ProfissionalSaudeResponse[];
  openCreateInitially?: boolean;
  onClearInitialCreate?: () => void;
  onCreateAgenda: (nova: Omit<AgendaResponse, 'id' | 'created_at'> & { abrir_imediatamente: boolean }) => void;
  onAbrirAgenda: (agendaId: string) => void;
  onCancelarAgenda: (
    agendaId: string,
    cancelamentoTotal: boolean,
    turnosIds: string[],
    motivo: string
  ) => void;
  onReabrirVagaTurno: (agendaId: string, turnoId: string) => void;
}

const DIAS_SEMANA_ORDEM: DiaSemana[] = [
  'DOM',
  'SEG',
  'TER',
  'QUA',
  'QUI',
  'SEX',
  'SAB',
];

const ABAS_ESPECIALIDADE: {
  id: 'TODAS' | EspecialidadeSaude;
  label: string;
}[] = [
  { id: 'TODAS', label: 'Todas' },
  { id: 'MEDICINA', label: 'Clínica Médica (ESF)' },
  { id: 'ENFERMAGEM', label: 'Enfermagem (ESF)' },
  { id: 'ODONTOLOGIA', label: 'Odontologia (eSB/ESF)' },
  { id: 'PSICOLOGIA', label: 'Psicologia (eMulti)' },
  { id: 'NUTRICAO', label: 'Nutrição (eMulti)' },
];

export const AgendasPage: React.FC<AgendasPageProps> = ({
  ubsAtual,
  agendas,
  profissionais,
  openCreateInitially = false,
  onClearInitialCreate,
  onCreateAgenda,
  onAbrirAgenda,
  onCancelarAgenda,
  onReabrirVagaTurno,
}) => {
  const [abaEspecialidade, setAbaEspecialidade] = useState<
    'TODAS' | EspecialidadeSaude
  >('TODAS');
  const [modoConfigurarNovoTurno, setModoConfigurarNovoTurno] =
    useState<boolean>(openCreateInitially);

  // Estado para o Modal de Justificativa de Cancelamento (RF04 / RN10)
  const [agendaParaCancelar, setAgendaParaCancelar] =
    useState<AgendaResponse | null>(null);
  const [cancelamentoTotal, setCancelamentoTotal] = useState<boolean>(true);
  const [turnosSelecionadosCancelamento, setTurnosSelecionadosCancelamento] =
    useState<string[]>([]);
  const [justificativaCancelamento, setJustificativaCancelamento] =
    useState<string>('');

  // Estado para o Modal de Turnos / Reabertura Manual de Vaga (RN05 / RF19)
  const [agendaTurnosModal, setAgendaTurnosModal] =
    useState<AgendaResponse | null>(null);
  const [avisoPecBanner, setAvisoPecBanner] = useState<string | null>(null);
  const [confirmacao, setConfirmacao] = useState<{
    title: string;
    message: string;
    confirmLabel: string;
    variant: 'primary' | 'danger' | 'success';
    onConfirm: () => void;
  } | null>(null);

  // Estado do formulário "Configurar Novo Turno" (Fiel a Configuração do Turno.svg)
  const profissionaisDaUbs = profissionais.filter(
    (p) => (!ubsAtual || p.ubs_id === ubsAtual.id) && p.ativo
  );
  const [profissionalId, setProfissionalId] = useState<string>(
    profissionaisDaUbs[0]?.id || ''
  );
  const [diasSelecionados, setDiasSelecionados] = useState<DiaSemana[]>([
    'SEG',
    'QUA',
  ]);
  const [dataInicio, setDataInicio] = useState<string>('2026-11-16');
  const [dataFim, setDataFim] = useState<string>('2026-12-18');
  const [horarioInicio, setHorarioInicio] = useState<string>('08:00');
  const [horarioFim, setHorarioFim] = useState<string>('12:00');
  const [duracaoMinutos, setDuracaoMinutos] = useState<number>(30);
  const [duracao, setDuracao] =
    useState<DuracaoAgenda>('SEMANAL');
  const [quantidadeVagas, setQuantidadeVagas] = useState<number>(16);
  const [tipoCategoria, setTipoCategoria] = useState<'LIVRE' | 'ESPECIFICA'>(
    'LIVRE'
  );
  const [classificacaoEspecifica, setClassificacaoEspecifica] =
    useState<Exclude<ClassificacaoAgenda, 'LIVRE'>>('GESTANTE');
  const [abrirImediatamente, setAbrirImediatamente] = useState<boolean>(true);

  const toggleDia = (dia: DiaSemana) => {
    setDiasSelecionados((prev) =>
      prev.includes(dia) ? prev.filter((d) => d !== dia) : [...prev, dia]
    );
  };

  const handleSalvarNovaAgenda = (e: React.FormEvent) => {
    e.preventDefault();
    const prof = profissionais.find((p) => p.id === profissionalId);
    if (!prof || !prof.ubs_id) {
      alert('Selecione um profissional de saúde vinculado à sua UBS.');
      return;
    }
    if (diasSelecionados.length === 0) {
      alert('Selecione pelo menos um dia da semana.');
      return;
    }

    const classificacaoFinal: ClassificacaoAgenda =
      tipoCategoria === 'LIVRE' ? 'LIVRE' : classificacaoEspecifica;
    const moduloInferido = MAPA_MODULO_POR_ESPECIALIDADE[prof.especialidade];

    setConfirmacao({
      title: 'Confirmar criação de agenda',
      message: `Deseja realmente criar esta agenda para "${prof.nome}" (${diasSelecionados.join(', ')} das ${horarioInicio} às ${horarioFim})?`,
      confirmLabel: 'Sim, criar agenda',
      variant: 'primary',
      onConfirm: () => {
        onCreateAgenda({
          ubs_id: prof.ubs_id!,
          profissional_saude_id: prof.id,
          modulo: moduloInferido,
          especialidade: prof.especialidade,
          classificacao: classificacaoFinal,
          status: abrirImediatamente ? 'AGENDA_ABERTA' : 'RASCUNHO',
          abrir_imediatamente: abrirImediatamente,
          data_inicio: dataInicio,
          data_fim: dataFim,
          dias_atendimento: diasSelecionados,
          horario_inicio: horarioInicio,
          horario_fim: horarioFim,
          duracao_agenda_minutos: duracaoMinutos,
          duracao,
          quantidade_vagas: quantidadeVagas,
          criado_por_funcionario_id: 'f0000001-0000-4000-8000-000000000002',
          turnos: [
            {
              id: `tu-${Date.now()}-1`,
              data_turno: dataInicio,
              horario_inicio: horarioInicio,
              horario_fim: horarioFim,
              vagas_totais: quantidadeVagas,
              vagas_disponiveis: quantidadeVagas,
              status: 'ATIVO',
            },
            {
              id: `tu-${Date.now()}-2`,
              data_turno: dataFim,
              horario_inicio: horarioInicio,
              horario_fim: horarioFim,
              vagas_totais: quantidadeVagas,
              vagas_disponiveis: quantidadeVagas,
              status: 'ATIVO',
            },
          ],
        });

        setConfirmacao(null);
        setModoConfigurarNovoTurno(false);
        onClearInitialCreate?.();
      },
    });
  };

  const handleConfirmarCancelamento = (e: React.FormEvent) => {
    e.preventDefault();
    if (!agendaParaCancelar) return;
    if (justificativaCancelamento.trim().length < 5) {
      alert('Informe uma justificativa com no mínimo 5 caracteres.');
      return;
    }
    if (!cancelamentoTotal && turnosSelecionadosCancelamento.length === 0) {
      alert(
        'Para cancelamento parcial, selecione ao menos um turno da agenda.'
      );
      return;
    }

    onCancelarAgenda(
      agendaParaCancelar.id,
      cancelamentoTotal,
      turnosSelecionadosCancelamento,
      justificativaCancelamento.trim()
    );
    setAvisoPecBanner(
      'ATENÇÃO: Cancele também no sistema oficial do governo (PEC) todas as consultas agendadas nos turnos afetados por este cancelamento.'
    );
    setAgendaParaCancelar(null);
    setJustificativaCancelamento('');
    setTurnosSelecionadosCancelamento([]);
  };

  // =========================================================================
  // TELA 2: CONFIGURAR NOVO TURNO (Fiel ao protótipo "Configuração do Turno.svg")
  // =========================================================================
  if (modoConfigurarNovoTurno) {
    const profSelecionado = profissionais.find((p) => p.id === profissionalId);

    return (
      <div className="max-w-3xl mx-auto">
        <div className="bg-white rounded-2xl border border-slate-200 shadow-xs p-8">
          <div className="mb-6">
            <h1 className="text-2xl font-bold text-slate-900">
              Configurar Novo Turno
            </h1>
            <p className="text-sm text-slate-500 mt-1">
              Preencha os detalhes para disponibilizar horários no portal e
              organizar os atendimentos da unidade.
            </p>
          </div>

          <form onSubmit={handleSalvarNovaAgenda} className="space-y-6">
            {/* Profissional de Saúde + Módulo inferido */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                  Profissional de Saúde
                </label>
                <select
                  value={profissionalId}
                  onChange={(e) => setProfissionalId(e.target.value)}
                  className="w-full px-3.5 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#004489]"
                >
                  {profissionaisDaUbs.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.nome} — {LABELS_ESPECIALIDADE[p.especialidade]} (
                      {p.registro_conselho})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                  Módulo APS
                </label>
                <input
                  type="text"
                  readOnly
                  value={
                    profSelecionado
                      ? `Módulo ${profSelecionado.modulo} (${LABELS_ESPECIALIDADE[profSelecionado.especialidade]})`
                      : '—'
                  }
                  className="w-full px-3.5 py-2.5 text-sm bg-slate-100 border border-slate-200 rounded-lg text-slate-700 font-semibold"
                />
              </div>
            </div>

            {/* Dias da Semana (Botões idênticos a Configuração do Turno.svg) */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-2">
                Dias da Semana
              </label>
              <div className="grid grid-cols-7 gap-2">
                {DIAS_SEMANA_ORDEM.map((dia) => {
                  const ativo = diasSelecionados.includes(dia);
                  return (
                    <button
                      key={dia}
                      type="button"
                      onClick={() => toggleDia(dia)}
                      className={`py-2.5 rounded-lg text-xs font-bold border transition-all ${
                        ativo
                          ? 'bg-[#004489] text-white border-[#004489] shadow-2xs'
                          : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                      }`}
                    >
                      {dia}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Período de Vigência (data_inicio e data_fim) */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                  Data de Início da Vigência
                </label>
                <input
                  type="date"
                  required
                  value={dataInicio}
                  onChange={(e) => setDataInicio(e.target.value)}
                  className="w-full px-3.5 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#004489]"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                  Data de Término da Vigência
                </label>
                <input
                  type="date"
                  required
                  value={dataFim}
                  onChange={(e) => setDataFim(e.target.value)}
                  className="w-full px-3.5 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#004489]"
                />
              </div>
            </div>

            {/* Horário de Início e Horário de Término */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                  Horário de Início
                </label>
                <input
                  type="time"
                  required
                  value={horarioInicio}
                  onChange={(e) => setHorarioInicio(e.target.value)}
                  className="w-full px-3.5 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#004489]"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                  Horário de Término
                </label>
                <input
                  type="time"
                  required
                  value={horarioFim}
                  onChange={(e) => setHorarioFim(e.target.value)}
                  className="w-full px-3.5 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#004489]"
                />
              </div>
            </div>

            {/* Duração da Agenda, Duração da Consulta e Vagas por Dia */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                  Duração da Agenda
                </label>
                <select
                  value={duracao}
                  onChange={(e) =>
                    setDuracao(e.target.value as DuracaoAgenda)
                  }
                  className="w-full px-3.5 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#004489]"
                >
                  <option value="SEMANAL">Semanal</option>
                  <option value="QUINZENAL">Quinzenal</option>
                  <option value="MENSAL">Mensal</option>
                  <option value="UNICA">Única</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                  Duração Consulta (min)
                </label>
                <input
                  type="number"
                  min={5}
                  max={240}
                  value={duracaoMinutos}
                  onChange={(e) => setDuracaoMinutos(Number(e.target.value))}
                  className="w-full px-3.5 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#004489]"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                  Vagas por Dia
                </label>
                <input
                  type="number"
                  min={1}
                  max={200}
                  value={quantidadeVagas}
                  onChange={(e) => setQuantidadeVagas(Number(e.target.value))}
                  className="w-full px-3.5 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#004489]"
                />
              </div>
            </div>

            {/* Categoria da Agenda */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-2">
                Categoria da Agenda
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <button
                  type="button"
                  onClick={() => setTipoCategoria('LIVRE')}
                  className={`p-4 rounded-xl border-2 text-left transition-all ${
                    tipoCategoria === 'LIVRE'
                      ? 'border-[#004489] bg-blue-50/50'
                      : 'border-slate-200 hover:border-slate-300'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-sm text-slate-900">
                      Agenda Livre
                    </span>
                    <span
                      className={`w-4 h-4 rounded-full border flex items-center justify-center ${
                        tipoCategoria === 'LIVRE'
                          ? 'border-[#004489] bg-[#004489]'
                          : 'border-slate-300'
                      }`}
                    >
                      {tipoCategoria === 'LIVRE' && (
                        <span className="w-1.5 h-1.5 rounded-full bg-white" />
                      )}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 mt-1">
                    Disponível para todo o público geral da unidade básica de
                    saúde.
                  </p>
                </button>

                <button
                  type="button"
                  onClick={() => setTipoCategoria('ESPECIFICA')}
                  className={`p-4 rounded-xl border-2 text-left transition-all ${
                    tipoCategoria === 'ESPECIFICA'
                      ? 'border-[#004489] bg-blue-50/50'
                      : 'border-slate-200 hover:border-slate-300'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-sm text-slate-900">
                      Específica
                    </span>
                    <span
                      className={`w-4 h-4 rounded-full border flex items-center justify-center ${
                        tipoCategoria === 'ESPECIFICA'
                          ? 'border-[#004489] bg-[#004489]'
                          : 'border-slate-300'
                      }`}
                    >
                      {tipoCategoria === 'ESPECIFICA' && (
                        <span className="w-1.5 h-1.5 rounded-full bg-white" />
                      )}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 mt-1">
                    Público-alvo específico: Gestante, Doença Crônica, Criança
                    ou Puérpera.
                  </p>
                </button>
              </div>

              {tipoCategoria === 'ESPECIFICA' && (
                <div className="mt-3 p-4 rounded-xl bg-slate-50 border border-slate-200">
                  <label className="block text-xs font-semibold text-slate-700 mb-2">
                    Selecione o Grupo Específico:
                  </label>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                    {(
                      [
                        ['GESTANTE', 'Gestantes'],
                        ['DOENCA_CRONICA', 'Doença Crônica'],
                        ['CRIANCA', 'Criança'],
                        ['PUERPERA', 'Puérpera'],
                      ] as const
                    ).map(([valor, titulo]) => (
                      <button
                        key={valor}
                        type="button"
                        onClick={() => setClassificacaoEspecifica(valor)}
                        className={`py-2 px-3 rounded-lg text-xs font-semibold border transition-colors ${
                          classificacaoEspecifica === valor
                            ? 'bg-[#004489] text-white border-[#004489]'
                            : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-100'
                        }`}
                      >
                        {titulo}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Abrir imediatamente */}
            <label className="flex items-center gap-2.5 text-sm text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={abrirImediatamente}
                onChange={(e) => setAbrirImediatamente(e.target.checked)}
                className="w-4 h-4 rounded border-slate-300 text-[#004489] focus:ring-[#004489]"
              />
              <span>Abrir agenda imediatamente para agendamentos</span>
            </label>

            {/* Botões de Ação */}
            <div className="pt-4 border-t border-slate-200 flex items-center justify-end gap-3">
              <button
                type="button"
                onClick={() => {
                  setModoConfigurarNovoTurno(false);
                  onClearInitialCreate?.();
                }}
                className="px-5 py-2.5 rounded-lg border border-slate-300 text-sm font-semibold text-slate-700 hover:bg-slate-50"
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="px-6 py-2.5 rounded-lg bg-[#004489] hover:bg-[#003366] text-white text-sm font-semibold shadow-xs"
              >
                Salvar Agenda
              </button>
            </div>
          </form>
        </div>

        <ConfirmModal
          open={!!confirmacao}
          title={confirmacao?.title ?? ''}
          message={confirmacao?.message ?? ''}
          confirmLabel={confirmacao?.confirmLabel}
          variant={confirmacao?.variant}
          onConfirm={() => confirmacao?.onConfirm()}
          onCancel={() => setConfirmacao(null)}
        />
      </div>
    );
  }

  // =========================================================================
  // TELA 1: GERENCIAMENTO DE AGENDAS (Fiel a "Gerenciamento de Agenda.svg")
  // =========================================================================
  const agendasFiltradas = agendas.filter((ag) => {
    if (ubsAtual && ag.ubs_id !== ubsAtual.id) return false;
    if (abaEspecialidade !== 'TODAS' && ag.especialidade !== abaEspecialidade)
      return false;
    return true;
  });

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Alerta de orientação do PEC (RF20 / RF21) */}
      {avisoPecBanner && (
        <div className="p-4 rounded-xl bg-amber-50 border border-amber-300 flex items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-bold text-amber-900">
                Orientação Obrigatória de Integração com o PEC
              </p>
              <p className="text-xs text-amber-800 mt-0.5">{avisoPecBanner}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setAvisoPecBanner(null)}
            className="text-amber-700 hover:text-amber-950"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Cabeçalho + Botão "+ Nova Agenda" */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Gerenciamento de Agendas
          </h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Configure turnos, módulos (ESF / eMulti), disponibilidades e
            categorias de atendimento para a equipe de saúde.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setModoConfigurarNovoTurno(true)}
          className="inline-flex items-center gap-2 bg-[#004489] hover:bg-[#003366] text-white font-semibold text-sm px-5 py-2.5 rounded-lg shadow-xs transition-colors"
        >
          <Plus className="w-4 h-4" />
          <span>Nova Agenda</span>
        </button>
      </div>

      {/* Abas de Especialidade / Módulo (Fiel a Gerenciamento de Agenda.svg) */}
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 pb-3">
        {ABAS_ESPECIALIDADE.map((aba) => {
          const ativa = abaEspecialidade === aba.id;
          return (
            <button
              key={aba.id}
              type="button"
              onClick={() => setAbaEspecialidade(aba.id)}
              className={`px-4 py-2 rounded-lg text-xs font-semibold transition-all ${
                ativa
                  ? 'bg-[#004489] text-white shadow-2xs'
                  : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-50'
              }`}
            >
              {aba.label}
            </button>
          );
        })}
      </div>

      {/* Tabela de Turnos Ativos / Agendas */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-2xs overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <h2 className="font-bold text-slate-900 text-base">
              Turnos e Agendas Configuradas
            </h2>
            <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-blue-50 text-[#004489]">
              {agendasFiltradas.length} registro(s)
            </span>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50/80 border-b border-slate-200 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                <th className="py-3.5 px-6">Profissional</th>
                <th className="py-3.5 px-4">Dias e Horário</th>
                <th className="py-3.5 px-4">Público / Categoria</th>
                <th className="py-3.5 px-4">Vagas / Turnos</th>
                <th className="py-3.5 px-4">Status</th>
                <th className="py-3.5 px-6 text-right">Ações</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 text-sm">
              {agendasFiltradas.map((ag) => {
                const prof = profissionais.find(
                  (p) => p.id === ag.profissional_saude_id
                );
                const iniciais = prof
                  ? prof.nome
                      .replace('Dr. ', '')
                      .replace('Dra. ', '')
                      .split(' ')
                      .slice(0, 2)
                      .map((n) => n[0])
                      .join('')
                  : 'PR';

                const turnosAtivos = ag.turnos.filter(
                  (t) => t.status === 'ATIVO'
                ).length;

                return (
                  <tr key={ag.id} className="hover:bg-slate-50/70">
                    <td className="py-4 px-6">
                      <div className="flex items-center gap-3">
                        <div className="w-9 h-9 rounded-full bg-blue-100 text-[#004489] font-bold text-xs flex items-center justify-center shrink-0">
                          {iniciais}
                        </div>
                        <div>
                          <p className="font-bold text-slate-900">
                            {prof ? prof.nome : 'Profissional'}
                          </p>
                          <p className="text-xs text-slate-500">
                            Módulo {ag.modulo} •{' '}
                            {LABELS_ESPECIALIDADE[ag.especialidade]}
                          </p>
                        </div>
                      </div>
                    </td>

                    <td className="py-4 px-4">
                      <div className="font-semibold text-slate-800 text-xs">
                        {ag.dias_atendimento.join(', ')}
                      </div>
                      <div className="text-xs text-slate-500 flex items-center gap-1 mt-0.5">
                        <Clock className="w-3.5 h-3.5" />
                        <span>
                          {ag.horario_inicio} - {ag.horario_fim}
                        </span>
                      </div>
                    </td>

                    <td className="py-4 px-4">
                      <span
                        className={`inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold ${
                          ag.classificacao === 'LIVRE'
                            ? 'bg-blue-50 text-[#004489]'
                            : 'bg-purple-100 text-purple-800'
                        }`}
                      >
                        {LABELS_CLASSIFICACAO[ag.classificacao]}
                      </span>
                    </td>

                    <td className="py-4 px-4 text-xs">
                      <div className="font-semibold text-slate-900">
                        {ag.quantidade_vagas} vagas / dia
                      </div>
                      <div className="text-slate-500">
                        {turnosAtivos} de {ag.turnos.length} turno(s) ativo(s)
                      </div>
                    </td>

                    <td className="py-4 px-4">
                      {ag.status === 'AGENDA_ABERTA' && (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">
                          <CheckCircle2 className="w-3.5 h-3.5" />
                          Aberto
                        </span>
                      )}
                      {ag.status === 'CANCELADA_PARCIALMENTE' && (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-100 text-amber-800">
                          Parcialmente Canc.
                        </span>
                      )}
                      {ag.status === 'CANCELADA_TOTALMENTE' && (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-red-100 text-red-800">
                          <XCircle className="w-3.5 h-3.5" />
                          Cancelada
                        </span>
                      )}
                      {ag.status === 'RASCUNHO' && (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-200 text-slate-700">
                          Rascunho
                        </span>
                      )}
                    </td>

                    <td className="py-4 px-6 text-right space-x-2">
                      {ag.status === 'RASCUNHO' && (
                        <button
                          type="button"
                          onClick={() =>
                            setConfirmacao({
                              title: 'Confirmar abertura de agenda',
                              message:
                                'Deseja realmente abrir esta agenda para agendamentos?',
                              confirmLabel: 'Sim, abrir agenda',
                              variant: 'success',
                              onConfirm: () => {
                                onAbrirAgenda(ag.id);
                                setConfirmacao(null);
                              },
                            })
                          }
                          className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
                        >
                          Abrir Agenda
                        </button>
                      )}

                      <button
                        type="button"
                        onClick={() => setAgendaTurnosModal(ag)}
                        className="px-3 py-1.5 rounded-lg border border-slate-300 hover:bg-slate-100 text-slate-700 text-xs font-semibold"
                      >
                        Turnos / Vagas
                      </button>

                      {ag.status !== 'CANCELADA_TOTALMENTE' && (
                        <button
                          type="button"
                          onClick={() => {
                            setAgendaParaCancelar(ag);
                            setCancelamentoTotal(true);
                            setTurnosSelecionadosCancelamento([]);
                            setJustificativaCancelamento('');
                          }}
                          className="px-3 py-1.5 rounded-lg border border-red-200 bg-red-50 hover:bg-red-100 text-red-700 text-xs font-semibold"
                        >
                          Cancelar
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* ===================================================================== */}
      {/* MODAL DE JUSTIFICATIVA DE CANCELAMENTO (Fiel ao protótipo + RF04/RN10) */}
      {/* ===================================================================== */}
      {agendaParaCancelar && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="w-full max-w-lg bg-white rounded-xl shadow-xl overflow-hidden border border-slate-200">
            <div className="bg-[#004489] text-white px-6 py-4 flex items-center justify-between">
              <h3 className="font-bold text-base">
                Justificativa de Cancelamento de Agenda
              </h3>
              <button
                type="button"
                onClick={() => setAgendaParaCancelar(null)}
                className="text-white/80 hover:text-white"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form
              onSubmit={handleConfirmarCancelamento}
              className="p-6 space-y-4"
            >
              {/* Tipo de Cancelamento: Total vs Parcial */}
              <div className="grid grid-cols-2 gap-2 p-1 bg-slate-100 rounded-lg">
                <button
                  type="button"
                  onClick={() => setCancelamentoTotal(true)}
                  className={`py-2 px-3 rounded-md text-xs font-semibold ${
                    cancelamentoTotal
                      ? 'bg-[#004489] text-white'
                      : 'text-slate-600'
                  }`}
                >
                  Cancelamento Total
                </button>
                <button
                  type="button"
                  onClick={() => setCancelamentoTotal(false)}
                  className={`py-2 px-3 rounded-md text-xs font-semibold ${
                    !cancelamentoTotal
                      ? 'bg-[#004489] text-white'
                      : 'text-slate-600'
                  }`}
                >
                  Cancelamento Parcial (Por Turno)
                </button>
              </div>

              {!cancelamentoTotal && (
                <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200 space-y-2 max-h-40 overflow-y-auto">
                  <p className="text-xs font-semibold text-slate-700">
                    Selecione os turnos que deseja cancelar:
                  </p>
                  {agendaParaCancelar.turnos.map((t) => (
                    <label
                      key={t.id}
                      className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        disabled={t.status === 'CANCELADO'}
                        checked={turnosSelecionadosCancelamento.includes(t.id)}
                        onChange={(e) => {
                          if (e.target.checked) {
                            setTurnosSelecionadosCancelamento((prev) => [
                              ...prev,
                              t.id,
                            ]);
                          } else {
                            setTurnosSelecionadosCancelamento((prev) =>
                              prev.filter((id) => id !== t.id)
                            );
                          }
                        }}
                      />
                      <span>
                        Dia <strong>{t.data_turno}</strong> ({t.horario_inicio}{' '}
                        - {t.horario_fim}) —{' '}
                        {t.status === 'ATIVO' ? 'Ativo' : 'Cancelado'}
                      </span>
                    </label>
                  ))}
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                  Motivo / Justificativa Obrigatória
                </label>
                <textarea
                  rows={4}
                  required
                  minLength={5}
                  value={justificativaCancelamento}
                  onChange={(e) =>
                    setJustificativaCancelamento(e.target.value)
                  }
                  placeholder="Descreva o motivo pelo qual a agenda ou o(s) turno(s) está(ão) sendo cancelado(s)..."
                  className="w-full p-3 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#004489]"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setAgendaParaCancelar(null)}
                  className="px-4 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700"
                >
                  Voltar
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-lg bg-red-600 hover:bg-red-700 text-white text-xs font-semibold"
                >
                  Confirmar Cancelamento
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ===================================================================== */}
      {/* MODAL DE TURNOS E REABERTURA MANUAL DE VAGA (RN05 / RF19 / RF20)      */}
      {/* ===================================================================== */}
      {agendaTurnosModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="w-full max-w-2xl bg-white rounded-xl shadow-xl overflow-hidden border border-slate-200">
            <div className="bg-[#004489] text-white px-6 py-4 flex items-center justify-between">
              <div>
                <h3 className="font-bold text-base">
                  Turnos de Atendimento e Reabertura de Vagas
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setAgendaTurnosModal(null)}
                className="text-white/80 hover:text-white"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 space-y-4">
              <div className="space-y-2.5 max-h-80 overflow-y-auto">
                {agendaTurnosModal.turnos.map((turno) => {
                  const podeReabrir =
                    turno.status === 'ATIVO' &&
                    turno.vagas_disponiveis < turno.vagas_totais;
                  return (
                    <div
                      key={turno.id}
                      className="p-4 rounded-xl border border-slate-200 flex items-center justify-between gap-4 bg-slate-50/60"
                    >
                      <div className="flex items-center gap-3">
                        <Calendar className="w-5 h-5 text-[#004489]" />
                        <div>
                          <p className="text-sm font-bold text-slate-900">
                            Data: {turno.data_turno} ({turno.horario_inicio} às{' '}
                            {turno.horario_fim})
                          </p>
                          <p className="text-xs text-slate-600">
                            Vagas disponíveis:{' '}
                            <strong>
                              {turno.vagas_disponiveis} / {turno.vagas_totais}
                            </strong>{' '}
                            • Status:{' '}
                            <strong>
                              {turno.status === 'ATIVO' ? 'Ativo' : 'Cancelado'}
                            </strong>
                            {turno.motivo_cancelamento
                              ? ` (${turno.motivo_cancelamento})`
                              : ''}
                          </p>
                        </div>
                      </div>

                      <button
                        type="button"
                        disabled={!podeReabrir}
                        onClick={() =>
                          setConfirmacao({
                            title: 'Confirmar reabertura de vaga',
                            message: `Deseja realmente reabrir +1 vaga no turno do dia ${turno.data_turno} (${turno.horario_inicio} às ${turno.horario_fim})?`,
                            confirmLabel: 'Sim, reabrir vaga',
                            variant: 'primary',
                            onConfirm: () => {
                              onReabrirVagaTurno(agendaTurnosModal.id, turno.id);
                              setAvisoPecBanner(
                                'ATENÇÃO: Vaga reaberta manualmente! Certifique-se de cancelar também no PEC a consulta anteriormente agendada para esta vaga.'
                              );
                              setConfirmacao(null);
                              setAgendaTurnosModal(null);
                            },
                          })
                        }
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#004489] hover:bg-[#003366] disabled:bg-slate-200 disabled:text-slate-400 text-white text-xs font-semibold transition-colors"
                      >
                        <RotateCcw className="w-3.5 h-3.5" />
                        <span>Reabrir +1 Vaga</span>
                      </button>
                    </div>
                  );
                })}
              </div>

              <div className="flex justify-end pt-2 border-t border-slate-200">
                <button
                  type="button"
                  onClick={() => setAgendaTurnosModal(null)}
                  className="px-4 py-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-xs font-semibold text-slate-700"
                >
                  Fechar
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      <ConfirmModal
        open={!!confirmacao}
        title={confirmacao?.title ?? ''}
        message={confirmacao?.message ?? ''}
        confirmLabel={confirmacao?.confirmLabel}
        variant={confirmacao?.variant}
        onConfirm={() => confirmacao?.onConfirm()}
        onCancel={() => setConfirmacao(null)}
      />
    </div>
  );
};
