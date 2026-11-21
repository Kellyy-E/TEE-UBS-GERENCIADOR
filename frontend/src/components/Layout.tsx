import React, { useState } from 'react';
import {
  Bell,
  Building2,
  Calendar,
  ChevronDown,
  ChevronRight,
  HelpCircle,
  LayoutGrid,
  LogOut,
  Settings,
  ShieldPlus,
  Users,
} from 'lucide-react';
import { RoleGestao, UBSResponse } from '../types/backend';

export type ActiveTab =
  | 'dashboard'
  | 'pessoas-profissionais'
  | 'pessoas-funcionarios'
  | 'agendas'
  | 'ubs';

interface LayoutProps {
  activeTab: ActiveTab;
  onChangeTab: (tab: ActiveTab) => void;
  currentUser: {
    nome: string;
    email: string;
    role: RoleGestao;
    ubs_id?: string | null;
  };
  ubsList: UBSResponse[];
  selectedUbsId: string;
  onSelectUbsId: (ubsId: string) => void;
  onLogout: () => void;
  children: React.ReactNode;
}

const HEADER_TITLES: Record<ActiveTab, string> = {
  dashboard: 'Dashboard - Visão Geral',
  'pessoas-profissionais': 'Pessoas • Profissionais da Saúde',
  'pessoas-funcionarios': 'Pessoas • Profissionais da Gestão',
  agendas: 'Agendas',
  ubs: 'Unidades Básicas de Saúde (UBS)',
};

export const Layout: React.FC<LayoutProps> = ({
  activeTab,
  onChangeTab,
  currentUser,
  ubsList,
  selectedUbsId,
  onSelectUbsId,
  onLogout,
  children,
}) => {
  const [pessoasOpen, setPessoasOpen] = useState<boolean>(
    activeTab.startsWith('pessoas-')
  );

  const isAdmin = currentUser.role === 'ADMIN';
  const isPessoasActive = activeTab.startsWith('pessoas-');
  const ubsAtual = ubsList.find((u) => u.id === selectedUbsId);

  return (
    <div className="h-screen overflow-hidden flex bg-[#F8FAFC]">
      {/* SIDEBAR ESQUERDA — Fixa na altura da tela (#EEF4FF + item ativo #7CE7AC) */}
      <aside className="w-64 h-full overflow-y-auto bg-[#EEF4FF] border-r border-slate-200 flex flex-col justify-between shrink-0 select-none">
        <div>
          {/* Logo ATENDE UBS */}
          <div className="px-5 py-5 flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#0052A5] flex items-center justify-center text-white shadow-sm">
              <ShieldPlus className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-[#004489] font-bold text-lg leading-tight">
                ATENDE UBS
              </h1>
              <p className="text-slate-500 text-xs font-medium">
                Portal de Agendamento
              </p>
            </div>
          </div>

          {/* Menu Principal */}
          <nav className="mt-4 px-3 space-y-1.5">
            {/* Dashboard */}
            <button
              type="button"
              onClick={() => onChangeTab('dashboard')}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                activeTab === 'dashboard'
                  ? 'bg-[#7CE7AC] text-[#064E3B] font-semibold shadow-xs'
                  : 'text-slate-700 hover:bg-blue-100/60'
              }`}
            >
              <LayoutGrid className="w-4 h-4" />
              <span>Dashboard</span>
            </button>

            {/* Aba Pessoas (Expansível como em "Aba Pessoas.png": Profissionais da Saúde & Funcionários) */}
            <div>
              <button
                type="button"
                onClick={() => {
                  setPessoasOpen((prev) => !prev);
                  if (!isPessoasActive) {
                    onChangeTab('pessoas-profissionais');
                  }
                }}
                className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  isPessoasActive
                    ? 'bg-[#7CE7AC] text-[#064E3B] font-semibold shadow-xs'
                    : 'text-slate-700 hover:bg-blue-100/60'
                }`}
              >
                <div className="flex items-center gap-3">
                  <Users className="w-4 h-4" />
                  <span>Pessoas</span>
                </div>
                {pessoasOpen ? (
                  <ChevronDown className="w-4 h-4 opacity-75" />
                ) : (
                  <ChevronRight className="w-4 h-4 opacity-75" />
                )}
              </button>

              {pessoasOpen && (
                <div className="mt-1 ml-7 pl-3 border-l-2 border-slate-300/80 space-y-1">
                  <button
                    type="button"
                    onClick={() => onChangeTab('pessoas-profissionais')}
                    className={`w-full text-left px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
                      activeTab === 'pessoas-profissionais'
                        ? 'text-[#004489] font-bold bg-blue-100/80'
                        : 'text-slate-600 hover:text-slate-900 hover:bg-blue-100/40'
                    }`}
                  >
                    Profissionais da Saúde
                  </button>
                  {isAdmin && (
                    <button
                      type="button"
                      onClick={() => onChangeTab('pessoas-funcionarios')}
                      className={`w-full text-left px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
                        activeTab === 'pessoas-funcionarios'
                          ? 'text-[#004489] font-bold bg-blue-100/80'
                          : 'text-slate-600 hover:text-slate-900 hover:bg-blue-100/40'
                      }`}
                    >
                      Profissionais da Gestão
                    </button>
                  )}
                </div>
              )}
            </div>

            {/* Agendas — visível apenas para Funcionário da UBS */}
            {!isAdmin && (
              <button
                type="button"
                onClick={() => onChangeTab('agendas')}
                className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  activeTab === 'agendas'
                    ? 'bg-[#7CE7AC] text-[#064E3B] font-semibold shadow-xs'
                    : 'text-slate-700 hover:bg-blue-100/60'
                }`}
              >
                <Calendar className="w-4 h-4" />
                <span>Agendas</span>
              </button>
            )}

            {/* Unidades UBS — visível apenas para Administrador */}
            {isAdmin && (
              <button
                type="button"
                onClick={() => onChangeTab('ubs')}
                className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  activeTab === 'ubs'
                    ? 'bg-[#7CE7AC] text-[#064E3B] font-semibold shadow-xs'
                    : 'text-slate-700 hover:bg-blue-100/60'
                }`}
              >
                <Building2 className="w-4 h-4" />
                <span>Unidades (UBS)</span>
              </button>
            )}
          </nav>
        </div>

        {/* Rodapé da Sidebar */}
        <div className="px-3 pb-5 pt-3 border-t border-slate-200/90 space-y-1">
          <div className="px-3.5 py-2 mb-2 rounded-lg bg-white/80 border border-slate-200/80">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Unidade Ativa
            </p>
            {isAdmin ? (
              <select
                value={selectedUbsId}
                onChange={(e) => onSelectUbsId(e.target.value)}
                className="mt-1 w-full bg-transparent text-xs font-semibold text-[#004489] focus:outline-none"
              >
                {ubsList.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.nome} ({u.ativa ? 'Ativa' : 'Inativa'})
                  </option>
                ))}
              </select>
            ) : (
              <p className="mt-1 text-xs font-semibold text-[#004489] truncate">
                {ubsAtual ? ubsAtual.nome : 'Sem unidade vinculada'}
              </p>
            )}
          </div>

          <button
            type="button"
            onClick={() =>
              alert(
                'ATENDE UBS — Portal de Gerenciamento de Atendimentos em UBS.\nEm caso de dúvidas, entre em contato com o suporte administrativo.'
              )
            }
            className="w-full flex items-center gap-3 px-3.5 py-2 rounded-lg text-sm font-medium text-slate-600 hover:bg-blue-100/60 transition-colors"
          >
            <HelpCircle className="w-4 h-4" />
            <span>Ajuda</span>
          </button>

          <button
            type="button"
            onClick={onLogout}
            className="w-full flex items-center gap-3 px-3.5 py-2 rounded-lg text-sm font-medium text-slate-600 hover:bg-red-100/70 hover:text-red-700 transition-colors"
          >
            <LogOut className="w-4 h-4" />
            <span>Sair</span>
          </button>
        </div>
      </aside>

      {/* CONTEÚDO PRINCIPAL */}
      <div className="flex-1 flex flex-col min-w-0 h-full overflow-hidden">
        {/* TOP HEADER AZUL MARINHO (#004489) — Fiel ao protótipo */}
        <header className="h-14 bg-[#004489] text-white px-8 flex items-center justify-between shadow-xs shrink-0">
          <h2 className="font-bold text-base tracking-tight">
            {HEADER_TITLES[activeTab]}
          </h2>

          <div className="flex items-center gap-4">
            <div className="hidden sm:flex items-center gap-2 bg-white/10 px-3 py-1 rounded-full text-xs">
              <span className="font-semibold text-[#7CE7AC]">
                {currentUser.role === 'ADMIN' ? 'Administrador' : 'Funcionário UBS'}
              </span>
              <span className="text-white/70">•</span>
              <span className="text-white/90">{currentUser.nome}</span>
            </div>

            <button
              type="button"
              title="Notificações"
              className="p-1.5 rounded-full hover:bg-white/10 transition-colors"
            >
              <Bell className="w-4 h-4" />
            </button>
            <button
              type="button"
              title="Configurações"
              className="p-1.5 rounded-full hover:bg-white/10 transition-colors"
            >
              <Settings className="w-4 h-4" />
            </button>
            <div className="w-8 h-8 rounded-full bg-[#7CE7AC] text-[#064E3B] font-bold text-xs flex items-center justify-center border-2 border-white/80">
              {currentUser.nome
                .split(' ')
                .slice(0, 2)
                .map((n) => n[0])
                .join('')
                .toUpperCase()}
            </div>
          </div>
        </header>

        {/* ÁREA DE PÁGINA */}
        <main className="flex-1 p-8 overflow-y-auto">{children}</main>
      </div>
    </div>
  );
};
