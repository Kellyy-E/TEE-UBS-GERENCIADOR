import React from 'react';
import {
  ArrowRight,
  Calendar,
  Plus,
  Stethoscope,
  Users,
} from 'lucide-react';
import { ActiveTab } from '../components/Layout';
import {
  AgendaResponse,
  LABELS_CLASSIFICACAO,
  LABELS_ESPECIALIDADE,
  ProfissionalGestaoResponse,
  ProfissionalSaudeResponse,
  UBSResponse,
} from '../types/backend';

interface DashboardPageProps {
  ubsAtual?: UBSResponse;
  agendas: AgendaResponse[];
  profissionais: ProfissionalSaudeResponse[];
  funcionarios: ProfissionalGestaoResponse[];
  isAdmin: boolean;
  onNavigate: (tab: ActiveTab) => void;
  onOpenNovaAgenda: () => void;
}

export const DashboardPage: React.FC<DashboardPageProps> = ({
  ubsAtual,
  agendas,
  profissionais,
  funcionarios,
  isAdmin,
  onNavigate,
  onOpenNovaAgenda,
}) => {
  const agendasDaUbs = agendas.filter(
    (a) => !ubsAtual || a.ubs_id === ubsAtual.id
  );
  const agendasAtivas = agendasDaUbs.filter(
    (a) =>
      a.status === 'AGENDA_ABERTA' || a.status === 'CANCELADA_PARCIALMENTE'
  );
  const profissionaisDaUbs = profissionais.filter(
    (p) => (!ubsAtual || p.ubs_id === ubsAtual.id) && p.ativo
  );
  const funcionariosDaUbs = funcionarios.filter(
    (f) => !ubsAtual || f.ubs_id === ubsAtual.id
  );

  const totalVagasDisponiveis = agendasAtivas.reduce(
    (acc, ag) =>
      acc +
      ag.turnos
        .filter((t) => t.status === 'ATIVO')
        .reduce((sum, t) => sum + t.vagas_disponiveis, 0),
    0
  );

  return (
    <div className="space-y-7 max-w-7xl mx-auto">
      {/* Cabeçalho da página — Fiel ao Dashboard.svg */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            ATENDE UBS - Painel Administrativo
          </h1>
          <p className="text-sm text-slate-500 mt-0.5">
            {ubsAtual
              ? `${ubsAtual.nome} • CNES ${ubsAtual.cnes} (${ubsAtual.horario_funcionamento})`
              : 'Visão geral das agendas, turnos e profissionais da unidade.'}
          </p>
        </div>

        {!isAdmin && (
          <button
            type="button"
            onClick={onOpenNovaAgenda}
            className="inline-flex items-center gap-2 bg-[#004489] hover:bg-[#003366] text-white font-semibold text-sm px-5 py-2.5 rounded-lg shadow-xs transition-colors"
          >
            <Plus className="w-4 h-4" />
            <span>Abrir Nova Agenda</span>
          </button>
        )}
      </div>

      {/* 3 Cards de Indicadores Superiores (Fiel ao layout de Dashboard.svg) */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <div className="bg-white rounded-xl border border-slate-200 p-5 flex items-center justify-between shadow-2xs">
          <div>
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
              Agendas Ativas
            </p>
            <p className="text-3xl font-bold text-slate-900 mt-2">
              {String(agendasAtivas.length).padStart(2, '0')}
            </p>
            <p className="text-xs text-slate-500 mt-1">
              Módulos ESF e eMulti configurados
            </p>
          </div>
          <div className="w-12 h-12 rounded-xl bg-blue-50 text-[#004489] flex items-center justify-center">
            <Calendar className="w-6 h-6" />
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 flex items-center justify-between shadow-2xs">
          <div>
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
              Corpo Clínico Ativo
            </p>
            <p className="text-3xl font-bold text-slate-900 mt-2">
              {String(profissionaisDaUbs.length).padStart(2, '0')}
            </p>
            <p className="text-xs text-slate-500 mt-1">
              {funcionariosDaUbs.length} funcionários de gestão vinculados
            </p>
          </div>
          <div className="w-12 h-12 rounded-xl bg-emerald-50 text-emerald-700 flex items-center justify-center">
            <Stethoscope className="w-6 h-6" />
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 flex items-center justify-between shadow-2xs">
          <div>
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
              Vagas Disponíveis nos Turnos
            </p>
            <p className="text-3xl font-bold text-slate-900 mt-2">
              {String(totalVagasDisponiveis).padStart(2, '0')}
            </p>
            <p className="text-xs text-slate-500 mt-1">
              Em turnos ativos da unidade
            </p>
          </div>
          <div className="w-12 h-12 rounded-xl bg-amber-50 text-amber-600 flex items-center justify-center">
            <Users className="w-6 h-6" />
          </div>
        </div>
      </div>

      {/* Grid Inferior em 2 Colunas (Tabela de Agendas/Turnos + Card Lateral Corpo Clínico) */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Coluna Esquerda (2/3): Agendas e Turnos da Unidade */}
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 shadow-2xs overflow-hidden flex flex-col">
          <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
            <div>
              <h2 className="font-bold text-slate-900 text-base">
                Agendas e Turnos da Unidade
              </h2>
              <p className="text-xs text-slate-500">
                Visão geral das agendas configuradas para a unidade
              </p>
            </div>
            {!isAdmin && (
              <button
                type="button"
                onClick={() => onNavigate('agendas')}
                className="text-xs font-semibold text-[#004489] hover:underline flex items-center gap-1"
              >
                <span>Ver Tudo</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            )}
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-slate-50/80 border-b border-slate-200 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <th className="py-3 px-5">Especialidade / Módulo</th>
                  <th className="py-3 px-4">Profissional</th>
                  <th className="py-3 px-4">Dias / Horário</th>
                  <th className="py-3 px-4">Classificação</th>
                  <th className="py-3 px-5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 text-sm">
                {agendasDaUbs.map((ag) => {
                  const prof = profissionais.find(
                    (p) => p.id === ag.profissional_saude_id
                  );
                  return (
                    <tr key={ag.id} className="hover:bg-slate-50/80">
                      <td className="py-3.5 px-5">
                        <div className="font-semibold text-slate-900">
                          {LABELS_ESPECIALIDADE[ag.especialidade]}
                        </div>
                        <span className="inline-block mt-0.5 text-[11px] font-semibold px-2 py-0.5 rounded-full bg-blue-50 text-[#004489]">
                          Módulo {ag.modulo}
                        </span>
                      </td>
                      <td className="py-3.5 px-4 text-slate-700 font-medium">
                        {prof ? prof.nome : 'Profissional'}
                      </td>
                      <td className="py-3.5 px-4 text-xs text-slate-600">
                        <div className="font-semibold text-slate-800">
                          {ag.dias_atendimento.join(', ')}
                        </div>
                        <div>
                          {ag.horario_inicio} - {ag.horario_fim}
                        </div>
                      </td>
                      <td className="py-3.5 px-4">
                        <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-slate-100 text-slate-700">
                          {LABELS_CLASSIFICACAO[ag.classificacao]}
                        </span>
                      </td>
                      <td className="py-3.5 px-5">
                        {ag.status === 'AGENDA_ABERTA' && (
                          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">
                            Agenda Aberta
                          </span>
                        )}
                        {ag.status === 'CANCELADA_PARCIALMENTE' && (
                          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-800">
                            Canc. Parcial
                          </span>
                        )}
                        {ag.status === 'CANCELADA_TOTALMENTE' && (
                          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-red-100 text-red-800">
                            Cancelada
                          </span>
                        )}
                        {ag.status === 'RASCUNHO' && (
                          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-slate-200 text-slate-700">
                            Rascunho
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        {/* Coluna Direita (1/3): Profissionais da Saúde por Módulo (ms-saude) */}
        <div className="bg-white rounded-xl border border-slate-200 shadow-2xs flex flex-col justify-between">
          <div>
            <div className="px-6 py-4 border-b border-slate-200">
              <h2 className="font-bold text-slate-900 text-base">
                Corpo Clínico da Unidade
              </h2>
              <p className="text-xs text-slate-500">
                Profissionais ativos vinculados à UBS
              </p>
            </div>

            <div className="p-5 space-y-3">
              {profissionaisDaUbs.slice(0, 5).map((prof) => (
                <div
                  key={prof.id}
                  className="p-3.5 rounded-xl border border-slate-200 bg-slate-50/50 flex items-center justify-between gap-3"
                >
                  <div>
                    <p className="text-sm font-bold text-slate-900">
                      {prof.nome}
                    </p>
                    <p className="text-xs text-slate-500">
                      {prof.registro_conselho}
                    </p>
                    <div className="mt-1.5 flex items-center gap-1.5">
                      <span className="text-[11px] font-semibold px-2 py-0.5 rounded-md bg-blue-100 text-[#004489]">
                        {prof.modulo}
                      </span>
                      <span className="text-[11px] font-medium px-2 py-0.5 rounded-md bg-emerald-100 text-emerald-800">
                        {LABELS_ESPECIALIDADE[prof.especialidade]}
                      </span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="px-6 py-3.5 border-t border-slate-200 bg-slate-50/60 rounded-b-xl">
            <button
              type="button"
              onClick={() => onNavigate('pessoas-profissionais')}
              className="w-full text-center text-xs font-semibold text-[#004489] hover:underline flex items-center justify-center gap-1"
            >
              <span>Gerenciar Profissionais da Saúde</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
