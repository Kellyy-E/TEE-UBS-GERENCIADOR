import React, { useState } from 'react';
import { ActiveTab, Layout } from './components/Layout';
import {
  INITIAL_AGENDAS,
  INITIAL_FUNCIONARIOS,
  INITIAL_PROFISSIONAIS_SAUDE,
  INITIAL_UBS,
} from './mocks/initialData';
import { AgendasPage } from './pages/AgendasPage';
import { DashboardPage } from './pages/DashboardPage';
import { FuncionariosPage } from './pages/FuncionariosPage';
import { LoginPage } from './pages/LoginPage';
import { ProfissionaisPage } from './pages/ProfissionaisPage';
import { UbsPage } from './pages/UbsPage';
import {
  AgendaResponse,
  ProfissionalGestaoResponse,
  ProfissionalSaudeResponse,
  RoleGestao,
  UBSResponse,
} from './types/backend';

export const App: React.FC = () => {
  const [ubsList, setUbsList] = useState<UBSResponse[]>(INITIAL_UBS);
  const [funcionarios, setFuncionarios] =
    useState<ProfissionalGestaoResponse[]>(INITIAL_FUNCIONARIOS);
  const [profissionais, setProfissionais] = useState<
    ProfissionalSaudeResponse[]
  >(INITIAL_PROFISSIONAIS_SAUDE);
  const [agendas, setAgendas] = useState<AgendaResponse[]>(INITIAL_AGENDAS);

  const [currentUser, setCurrentUser] = useState<{
    id: string;
    nome: string;
    email: string;
    role: RoleGestao;
    ubs_id?: string | null;
  } | null>({
    id: 'f0000001-0000-4000-8000-000000000002',
    nome: 'Eurikelly Luiza Alves',
    email: 'eurikelly.gestao@ubscentral.gov.br',
    role: 'FUNCIONARIO_UBS',
    ubs_id: 'a1b2c3d4-0001-4000-8000-000000000001',
  });

  const [selectedUbsId, setSelectedUbsId] = useState<string>(
    INITIAL_UBS[0].id
  );
  const [activeTab, setActiveTab] = useState<ActiveTab>('dashboard');
  const [openCreateAgendaDirectly, setOpenCreateAgendaDirectly] =
    useState<boolean>(false);

  if (!currentUser) {
    return (
      <LoginPage
        funcionarios={funcionarios}
        profissionaisSaude={profissionais}
        onLoginSuccess={(user) => {
          setCurrentUser(user);
          if (user.ubs_id) {
            setSelectedUbsId(user.ubs_id);
          }
        }}
      />
    );
  }

  const ubsAtual = ubsList.find((u) => u.id === selectedUbsId) || ubsList[0];

  // Handlers de mutação local (espelhando as rotas e cascata RabbitMQ do back-end)
  const handleCreateAgenda = (nova: Omit<AgendaResponse, 'id' | 'created_at'>) => {
    const agendaCriada: AgendaResponse = {
      ...nova,
      id: `ag-${Date.now()}`,
      created_at: new Date().toISOString(),
    };
    setAgendas((prev) => [agendaCriada, ...prev]);
  };

  const handleAbrirAgenda = (agendaId: string) => {
    setAgendas((prev) =>
      prev.map((a) =>
        a.id === agendaId ? { ...a, status: 'AGENDA_ABERTA' } : a
      )
    );
  };

  const handleCancelarAgenda = (
    agendaId: string,
    cancelamentoTotal: boolean,
    turnosIds: string[],
    motivo: string
  ) => {
    setAgendas((prev) =>
      prev.map((a) => {
        if (a.id !== agendaId) return a;
        if (cancelamentoTotal) {
          return {
            ...a,
            status: 'CANCELADA_TOTALMENTE',
            motivo_cancelamento: motivo,
            turnos: a.turnos.map((t) => ({
              ...t,
              status: 'CANCELADO',
              vagas_disponiveis: 0,
              motivo_cancelamento: motivo,
            })),
          };
        }
        return {
          ...a,
          status: 'CANCELADA_PARCIALMENTE',
          motivo_cancelamento: motivo,
          turnos: a.turnos.map((t) =>
            turnosIds.includes(t.id)
              ? {
                  ...t,
                  status: 'CANCELADO',
                  vagas_disponiveis: 0,
                  motivo_cancelamento: motivo,
                }
              : t
          ),
        };
      })
    );
  };

  const handleReabrirVagaTurno = (agendaId: string, turnoId: string) => {
    setAgendas((prev) =>
      prev.map((a) => {
        if (a.id !== agendaId) return a;
        return {
          ...a,
          turnos: a.turnos.map((t) =>
            t.id === turnoId && t.vagas_disponiveis < t.vagas_totais
              ? { ...t, vagas_disponiveis: t.vagas_disponiveis + 1 }
              : t
          ),
        };
      })
    );
  };

  const handleCreateProfissional = (
    novo: Omit<
      ProfissionalSaudeResponse,
      'id' | 'created_at' | 'updated_at' | 'cadastrado_por_id'
    >
  ) => {
    const criado: ProfissionalSaudeResponse = {
      ...novo,
      id: `prof-${Date.now()}`,
      cadastrado_por_id: currentUser.id,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };
    setProfissionais((prev) => [criado, ...prev]);
  };

  const handleUpdateProfissional = (
    id: string,
    dados: Partial<ProfissionalSaudeResponse>
  ) => {
    setProfissionais((prev) =>
      prev.map((p) =>
        p.id === id
          ? { ...p, ...dados, updated_at: new Date().toISOString() }
          : p
      )
    );
    // Simula cascata RabbitMQ: saude.profissional_desativado -> cancela agendas
    if (dados.ativo === false) {
      setAgendas((prev) =>
        prev.map((a) =>
          a.profissional_saude_id === id &&
          a.status !== 'CANCELADA_TOTALMENTE'
            ? {
                ...a,
                status: 'CANCELADA_TOTALMENTE',
                motivo_cancelamento:
                  'Cancelamento automático: Profissional desativado pela gestão',
                turnos: a.turnos.map((t) => ({
                  ...t,
                  status: 'CANCELADO',
                  vagas_disponiveis: 0,
                })),
              }
            : a
        )
      );
    }
  };

  const handleCreateFuncionario = (
    novo: Omit<ProfissionalGestaoResponse, 'id' | 'created_at' | 'updated_at'>
  ) => {
    const criado: ProfissionalGestaoResponse = {
      ...novo,
      id: `func-${Date.now()}`,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };
    setFuncionarios((prev) => [criado, ...prev]);
  };

  const handleUpdateFuncionario = (
    id: string,
    dados: Partial<ProfissionalGestaoResponse>
  ) => {
    setFuncionarios((prev) =>
      prev.map((f) =>
        f.id === id
          ? { ...f, ...dados, updated_at: new Date().toISOString() }
          : f
      )
    );
  };

  const handleCreateUbs = (
    nova: Omit<UBSResponse, 'id' | 'created_at' | 'updated_at' | 'ativa'>
  ) => {
    const criada: UBSResponse = {
      ...nova,
      id: `ubs-${Date.now()}`,
      ativa: true,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };
    setUbsList((prev) => [...prev, criada]);
  };

  const handleUpdateUbs = (id: string, dados: Partial<UBSResponse>) => {
    setUbsList((prev) =>
      prev.map((u) =>
        u.id === id
          ? { ...u, ...dados, updated_at: new Date().toISOString() }
          : u
      )
    );
    // Simula cascata RabbitMQ: ubs.atualizada (ativa=false) -> desativa profissionais e agendas
    if (dados.ativa === false) {
      setProfissionais((prev) =>
        prev.map((p) => (p.ubs_id === id ? { ...p, ativo: false } : p))
      );
      setAgendas((prev) =>
        prev.map((a) =>
          a.ubs_id === id
            ? {
                ...a,
                status: 'CANCELADA_TOTALMENTE',
                motivo_cancelamento: 'Cancelamento automático: UBS inativada',
                turnos: a.turnos.map((t) => ({
                  ...t,
                  status: 'CANCELADO',
                  vagas_disponiveis: 0,
                })),
              }
            : a
        )
      );
    }
  };

  return (
    <Layout
      activeTab={activeTab}
      onChangeTab={(tab) => {
        setOpenCreateAgendaDirectly(false);
        setActiveTab(tab);
      }}
      currentUser={currentUser}
      ubsList={ubsList}
      selectedUbsId={selectedUbsId}
      onSelectUbsId={setSelectedUbsId}
      onLogout={() => setCurrentUser(null)}
    >
      {activeTab === 'dashboard' && (
        <DashboardPage
          ubsAtual={ubsAtual}
          agendas={agendas}
          profissionais={profissionais}
          funcionarios={funcionarios}
          onNavigate={setActiveTab}
          onOpenNovaAgenda={() => {
            setOpenCreateAgendaDirectly(true);
            setActiveTab('agendas');
          }}
        />
      )}

      {activeTab === 'agendas' && (
        <AgendasPage
          ubsAtual={ubsAtual}
          agendas={agendas}
          profissionais={profissionais}
          openCreateInitially={openCreateAgendaDirectly}
          onClearInitialCreate={() => setOpenCreateAgendaDirectly(false)}
          onCreateAgenda={handleCreateAgenda}
          onAbrirAgenda={handleAbrirAgenda}
          onCancelarAgenda={handleCancelarAgenda}
          onReabrirVagaTurno={handleReabrirVagaTurno}
        />
      )}

      {activeTab === 'pessoas-profissionais' && (
        <ProfissionaisPage
          ubsAtual={ubsAtual}
          profissionais={profissionais}
          agendas={agendas}
          onCreateProfissional={handleCreateProfissional}
          onUpdateProfissional={handleUpdateProfissional}
          onNavigateAgendas={() => setActiveTab('agendas')}
        />
      )}

      {activeTab === 'pessoas-funcionarios' && (
        <FuncionariosPage
          ubsList={ubsList}
          funcionarios={funcionarios}
          onCreateFuncionario={handleCreateFuncionario}
          onUpdateFuncionario={handleUpdateFuncionario}
        />
      )}

      {activeTab === 'ubs' && (
        <UbsPage
          ubsList={ubsList}
          onCreateUbs={handleCreateUbs}
          onUpdateUbs={handleUpdateUbs}
        />
      )}
    </Layout>
  );
};
