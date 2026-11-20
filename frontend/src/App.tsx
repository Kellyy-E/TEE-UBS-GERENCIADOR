import React, { useState } from 'react';
import { ActiveTab, Layout } from './components/Layout';
import { AgendasPage } from './pages/AgendasPage';
import { DashboardPage } from './pages/DashboardPage';
import { FuncionariosPage } from './pages/FuncionariosPage';
import { LoginPage } from './pages/LoginPage';
import { ProfissionaisPage } from './pages/ProfissionaisPage';
import { UbsPage } from './pages/UbsPage';
import { api, authToken } from './services/api';
import { AgendaResponse, ProfissionalGestaoResponse, ProfissionalSaudeResponse, RoleGestao, UBSResponse } from './types/backend';

type User = { id: string; nome: string; email: string; role: RoleGestao; ubs_id?: string | null };

export const App: React.FC = () => {
  const [ubsList, setUbsList] = useState<UBSResponse[]>([]);
  const [funcionarios, setFuncionarios] = useState<ProfissionalGestaoResponse[]>([]);
  const [profissionais, setProfissionais] = useState<ProfissionalSaudeResponse[]>([]);
  const [agendas, setAgendas] = useState<AgendaResponse[]>([]);
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [selectedUbsId, setSelectedUbsId] = useState('');
  const [activeTab, setActiveTab] = useState<ActiveTab>('dashboard');
  const [openCreateAgendaDirectly, setOpenCreateAgendaDirectly] = useState(false);

  const carregarDados = async () => {
    // allSettled: perfis sem permissão em alguma listagem (ex.: profissional da saúde) não derrubam o login
    const [ubs, funcs, profs, ags] = await Promise.allSettled([
      api.listUbs(), api.listFuncionarios(), api.listProfissionais(), api.listAgendas(),
    ]);
    const ok = <T,>(r: PromiseSettledResult<T[]>): T[] => (r.status === 'fulfilled' ? r.value : []);
    const dados = { ubs: ok(ubs), funcs: ok(funcs), profs: ok(profs), ags: ok(ags) };
    setUbsList(dados.ubs); setFuncionarios(dados.funcs); setProfissionais(dados.profs); setAgendas(dados.ags);
    return dados;
  };

  const handleLogin = async (user: User) => {
    const dados = await carregarDados();
    setCurrentUser(user);
    setSelectedUbsId(user.ubs_id ?? dados.ubs[0]?.id ?? '');
  };

  if (!currentUser) return <LoginPage funcionarios={funcionarios} profissionaisSaude={profissionais} onLoginSuccess={handleLogin} />;
  const ubsAtual = ubsList.find((u) => u.id === selectedUbsId) ?? ubsList[0];

  const handleCreateAgenda = async (nova: Omit<AgendaResponse, 'id' | 'created_at'> & { abrir_imediatamente: boolean }) => {
    const criada = await api.createAgenda(nova);
    setAgendas((prev) => [criada, ...prev]);
  };
  const handleAbrirAgenda = async (id: string) => {
    const atualizada = await api.openAgenda(id);
    setAgendas((prev) => prev.map((a) => a.id === id ? atualizada : a));
  };
  const handleCancelarAgenda = async (id: string, total: boolean, turnosIds: string[], motivo: string) => {
    const atualizada = await api.cancelAgenda(id, { cancelamento_total: total, turnos_ids: turnosIds, motivo });
    setAgendas((prev) => prev.map((a) => a.id === id ? atualizada : a));
  };
  const handleReabrirVagaTurno = async (_agendaId: string, turnoId: string) => {
    await api.reopenSlot(turnoId);
    const atualizadas = await api.listAgendas(); setAgendas(atualizadas);
  };
  const handleCreateProfissional = async (novo: Omit<ProfissionalSaudeResponse, 'id' | 'created_at' | 'updated_at' | 'cadastrado_por_id'> & { senha: string }) => {
    const criado = await api.createProfissional(novo); setProfissionais((prev) => [criado, ...prev]);
  };
  const handleUpdateProfissional = async (id: string, dados: Partial<ProfissionalSaudeResponse>) => {
    const atualizado = await api.updateProfissional(id, dados); setProfissionais((prev) => prev.map((p) => p.id === id ? atualizado : p));
    if (!atualizado.ativo) setAgendas(await api.listAgendas());
  };
  const handleCreateFuncionario = async (novo: Omit<ProfissionalGestaoResponse, 'id' | 'created_at' | 'updated_at'> & { senha: string }) => {
    const criado = await api.createFuncionario(novo); setFuncionarios((prev) => [criado, ...prev]);
  };
  const handleUpdateFuncionario = async (id: string, dados: Partial<ProfissionalGestaoResponse>) => {
    const atualizado = await api.updateFuncionario(id, dados); setFuncionarios((prev) => prev.map((f) => f.id === id ? atualizado : f));
  };
  const handleCreateUbs = async (nova: Omit<UBSResponse, 'id' | 'created_at' | 'updated_at' | 'ativa'>) => {
    const criada = await api.createUbs(nova); setUbsList((prev) => [...prev, criada]); setSelectedUbsId(criada.id);
  };
  const handleUpdateUbs = async (id: string, dados: Partial<UBSResponse>) => {
    const atualizada = await api.updateUbs(id, dados); setUbsList((prev) => prev.map((u) => u.id === id ? atualizada : u));
    if (!atualizada.ativa) { const atualizadas = await Promise.all([api.listProfissionais(), api.listAgendas()]); setProfissionais(atualizadas[0]); setAgendas(atualizadas[1]); }
  };

  if (!ubsAtual) return <Layout activeTab="ubs" onChangeTab={setActiveTab} currentUser={currentUser} ubsList={ubsList} selectedUbsId={selectedUbsId} onSelectUbsId={setSelectedUbsId} onLogout={() => { authToken.clear(); setCurrentUser(null); }}><div className="p-6 space-y-4"><h2 className="text-xl font-semibold">Cadastre a primeira UBS</h2><p className="text-sm text-slate-600">É necessário cadastrar uma Unidade Básica de Saúde antes de criar funcionários, profissionais ou agendas.</p><UbsPage ubsList={ubsList} onCreateUbs={handleCreateUbs} onUpdateUbs={handleUpdateUbs} /></div></Layout>;

  return <Layout activeTab={activeTab} onChangeTab={(tab) => { setOpenCreateAgendaDirectly(false); setActiveTab(tab); }} currentUser={currentUser} ubsList={ubsList} selectedUbsId={selectedUbsId} onSelectUbsId={setSelectedUbsId} onLogout={() => { authToken.clear(); setCurrentUser(null); }}>
    {activeTab === 'dashboard' && <DashboardPage ubsAtual={ubsAtual} agendas={agendas} profissionais={profissionais} funcionarios={funcionarios} onNavigate={setActiveTab} onOpenNovaAgenda={() => { setOpenCreateAgendaDirectly(true); setActiveTab('agendas'); }} />}
    {activeTab === 'agendas' && <AgendasPage ubsAtual={ubsAtual} agendas={agendas} profissionais={profissionais} openCreateInitially={openCreateAgendaDirectly} onClearInitialCreate={() => setOpenCreateAgendaDirectly(false)} onCreateAgenda={handleCreateAgenda} onAbrirAgenda={handleAbrirAgenda} onCancelarAgenda={handleCancelarAgenda} onReabrirVagaTurno={handleReabrirVagaTurno} />}
    {activeTab === 'pessoas-profissionais' && <ProfissionaisPage ubsAtual={ubsAtual} profissionais={profissionais} agendas={agendas} onCreateProfissional={handleCreateProfissional} onUpdateProfissional={handleUpdateProfissional} onNavigateAgendas={() => setActiveTab('agendas')} />}
    {activeTab === 'pessoas-funcionarios' && <FuncionariosPage ubsList={ubsList} funcionarios={funcionarios} onCreateFuncionario={handleCreateFuncionario} onUpdateFuncionario={handleUpdateFuncionario} />}
    {activeTab === 'ubs' && <UbsPage ubsList={ubsList} onCreateUbs={handleCreateUbs} onUpdateUbs={handleUpdateUbs} />}
  </Layout>;
};