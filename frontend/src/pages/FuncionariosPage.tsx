import React, { useState } from 'react';
import {
  CheckCircle2,
  Edit3,
  Search,
  Shield,
  UserPlus,
  X,
  XCircle,
} from 'lucide-react';
import { ConfirmModal } from '../components/ConfirmModal';
import {
  ProfissionalGestaoResponse,
  RoleGestao,
  UBSResponse,
} from '../types/backend';

interface FuncionariosPageProps {
  ubsList: UBSResponse[];
  funcionarios: ProfissionalGestaoResponse[];
  onCreateFuncionario: (
    novo: Omit<ProfissionalGestaoResponse, 'id' | 'created_at' | 'updated_at'> & { senha: string }
  ) => void;
  onUpdateFuncionario: (
    id: string,
    dados: Partial<ProfissionalGestaoResponse>
  ) => void;
}

export const FuncionariosPage: React.FC<FuncionariosPageProps> = ({
  ubsList,
  funcionarios,
  onCreateFuncionario,
  onUpdateFuncionario,
}) => {
  const [termoBusca, setTermoBusca] = useState<string>('');
  const [modalAberto, setModalAberto] = useState<boolean>(false);
  const [editandoFunc, setEditandoFunc] =
    useState<ProfissionalGestaoResponse | null>(null);

  const [nome, setNome] = useState<string>('');
  const [email, setEmail] = useState<string>('');
  const [cpf, setCpf] = useState<string>('');
  const [senha, setSenha] = useState<string>('');
  const [role, setRole] = useState<RoleGestao>('FUNCIONARIO_UBS');
  const [ubsId, setUbsId] = useState<string>(ubsList[0]?.id || '');
  const [ativo, setAtivo] = useState<boolean>(true);
  const [confirmacao, setConfirmacao] = useState<{
    title: string;
    message: string;
    confirmLabel: string;
    variant: 'primary' | 'danger' | 'success';
    onConfirm: () => void;
  } | null>(null);

  const funcionariosFiltrados = funcionarios.filter((f) => {
    if (!termoBusca.trim()) return true;
    const q = termoBusca.toLowerCase();
    return (
      f.nome.toLowerCase().includes(q) ||
      f.email.toLowerCase().includes(q) ||
      f.cpf.toLowerCase().includes(q)
    );
  });

  const abrirModalNovo = () => {
    setEditandoFunc(null);
    setNome('');
    setEmail('');
    setCpf('');
    setSenha('');
    setRole('FUNCIONARIO_UBS');
    setUbsId(ubsList[0]?.id || '');
    setAtivo(true);
    setModalAberto(true);
  };

  const abrirModalEdicao = (f: ProfissionalGestaoResponse) => {
    setEditandoFunc(f);
    setNome(f.nome);
    setEmail(f.email);
    setCpf(f.cpf);
    setRole(f.role);
    setUbsId(f.ubs_id || ubsList[0]?.id || '');
    setAtivo(f.ativo);
    setModalAberto(true);
  };

  const handleSalvar = (e: React.FormEvent) => {
    e.preventDefault();
    if (role === 'FUNCIONARIO_UBS' && !ubsId) {
      alert(
        'Selecione uma Unidade Básica de Saúde para vincular o funcionário.'
      );
      return;
    }

    const executarSalvamento = () => {
      if (editandoFunc) {
        onUpdateFuncionario(editandoFunc.id, {
          nome,
          email,
          role,
          ubs_id: role === 'ADMIN' ? null : ubsId,
          ativo,
        });
      } else {
        onCreateFuncionario({
          nome,
          email,
          cpf,
          senha,
          role: 'FUNCIONARIO_UBS',
          ubs_id: ubsId,
          ativo: true,
        });
      }
      setConfirmacao(null);
      setModalAberto(false);
    };

    if (!editandoFunc) {
      setConfirmacao({
        title: 'Confirmar cadastro de funcionário',
        message: `Deseja realmente cadastrar "${nome}" como profissional da gestão?`,
        confirmLabel: 'Sim, cadastrar',
        variant: 'primary',
        onConfirm: executarSalvamento,
      });
      return;
    }

    if (ativo !== editandoFunc.ativo) {
      setConfirmacao({
        title: ativo ? 'Confirmar ativação de acesso' : 'Confirmar desativação de acesso',
        message: ativo
          ? `Deseja realmente reativar o acesso ao sistema de "${nome}"?`
          : `Deseja realmente desativar (revogar) o acesso ao sistema de "${nome}"?`,
        confirmLabel: ativo ? 'Sim, ativar acesso' : 'Sim, desativar acesso',
        variant: ativo ? 'success' : 'danger',
        onConfirm: executarSalvamento,
      });
      return;
    }

    executarSalvamento();
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Profissionais da Gestão
          </h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Gerenciamento de funcionários, perfis e acessos administrativos das
            unidades.
          </p>
        </div>

        <button
          type="button"
          onClick={abrirModalNovo}
          className="inline-flex items-center gap-2 bg-[#004489] hover:bg-[#003366] text-white font-semibold text-sm px-5 py-2.5 rounded-lg shadow-xs transition-colors"
        >
          <UserPlus className="w-4 h-4" />
          <span>Cadastrar Funcionário</span>
        </button>
      </div>

      {/* Barra de Busca */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-2xs flex items-end gap-3">
        <div className="flex-1">
          <label className="block text-xs font-semibold text-slate-700 mb-1.5">
            Buscar Funcionário
          </label>
          <input
            type="text"
            value={termoBusca}
            onChange={(e) => setTermoBusca(e.target.value)}
            placeholder="Nome completo, CPF ou e-mail institucional..."
            className="w-full px-4 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#004489]"
          />
        </div>
        <button
          type="button"
          className="inline-flex items-center gap-2 bg-[#004489] text-white font-semibold text-sm px-6 py-2.5 rounded-lg"
        >
          <Search className="w-4 h-4" />
          <span>Pesquisar</span>
        </button>
      </div>

      {/* Tabela de Funcionários */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-2xs overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
          <h2 className="font-bold text-slate-900 text-base">
            Profissionais da Gestão Cadastrados
          </h2>
          <span className="text-xs font-semibold text-slate-500">
            {funcionariosFiltrados.length} registro(s)
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50/80 border-b border-slate-200 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                <th className="py-3.5 px-6">Nome / E-mail</th>
                <th className="py-3.5 px-4">CPF</th>
                <th className="py-3.5 px-4">Perfil</th>
                <th className="py-3.5 px-4">UBS Vinculada</th>
                <th className="py-3.5 px-4">Status de Acesso</th>
                <th className="py-3.5 px-6 text-right">Ações</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 text-sm">
              {funcionariosFiltrados.map((f) => {
                const ubs = ubsList.find((u) => u.id === f.ubs_id);
                return (
                  <tr key={f.id} className="hover:bg-slate-50">
                    <td className="py-4 px-6">
                      <div className="font-bold text-slate-900">{f.nome}</div>
                      <div className="text-xs text-slate-500">{f.email}</div>
                    </td>
                    <td className="py-4 px-4 text-xs font-mono text-slate-600">
                      {f.cpf}
                    </td>
                    <td className="py-4 px-4">
                      <span
                        className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                          f.role === 'ADMIN'
                            ? 'bg-purple-100 text-purple-800'
                            : 'bg-blue-100 text-[#004489]'
                        }`}
                      >
                        <Shield className="w-3 h-3" />
                        {f.role === 'ADMIN' ? 'Administrador' : 'Funcionário UBS'}
                      </span>
                    </td>
                    <td className="py-4 px-4 text-xs font-medium text-slate-700">
                      {f.role === 'ADMIN'
                        ? 'Todas as Unidades'
                        : ubs
                          ? ubs.nome
                          : f.ubs_id}
                    </td>
                    <td className="py-4 px-4">
                      {f.ativo ? (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">
                          <CheckCircle2 className="w-3.5 h-3.5" />
                          Ativo
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-red-100 text-red-800">
                          <XCircle className="w-3.5 h-3.5" />
                          Revogado
                        </span>
                      )}
                    </td>
                    <td className="py-4 px-6 text-right space-x-2">
                      <button
                        type="button"
                        onClick={() => abrirModalEdicao(f)}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 hover:bg-slate-100 text-xs font-semibold text-slate-700"
                      >
                        <Edit3 className="w-3.5 h-3.5" />
                        <span>Editar Acesso</span>
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Modal de Cadastro / Edição */}
      {modalAberto && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="w-full max-w-lg bg-white rounded-xl shadow-xl overflow-hidden border border-slate-200">
            <div className="bg-[#004489] text-white px-6 py-4 flex items-center justify-between">
              <h3 className="font-bold text-base">
                {editandoFunc
                  ? 'Gerenciar Acesso do Funcionário'
                  : 'Cadastrar Funcionário da UBS'}
              </h3>
              <button
                type="button"
                onClick={() => setModalAberto(false)}
                className="text-white/80 hover:text-white"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleSalvar} className="p-6 space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Nome Completo
                </label>
                <input
                  type="text"
                  required
                  value={nome}
                  onChange={(e) => setNome(e.target.value)}
                  className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-lg"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    E-mail
                  </label>
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-lg"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    CPF
                  </label>
                  <input
                    type="text"
                    required
                    disabled={!!editandoFunc}
                    value={cpf}
                    onChange={(e) => setCpf(e.target.value)}
                    className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-lg disabled:bg-slate-100"
                  />
                </div>
              </div>

              {!editandoFunc && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Senha inicial (mínimo 6 caracteres)</label>
                  <input type="password" minLength={6} required value={senha} onChange={(e) => setSenha(e.target.value)} className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-lg" />
                </div>
              )}

              {editandoFunc && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Perfil de Acesso
                  </label>
                  <select
                    value={role}
                    onChange={(e) => setRole(e.target.value as RoleGestao)}
                    className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-lg"
                  >
                    <option value="FUNCIONARIO_UBS">Funcionário da UBS</option>
                    <option value="ADMIN">Administrador</option>
                  </select>
                </div>
              )}

              {role === 'FUNCIONARIO_UBS' && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Unidade Básica de Saúde Vinculada
                  </label>
                  <select
                    value={ubsId}
                    onChange={(e) => setUbsId(e.target.value)}
                    className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-lg"
                  >
                    {ubsList.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.nome} (CNES {u.cnes})
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {editandoFunc && (
                <label className="flex items-center gap-2 text-sm text-slate-700 cursor-pointer pt-1">
                  <input
                    type="checkbox"
                    checked={ativo}
                    onChange={(e) => setAtivo(e.target.checked)}
                    className="w-4 h-4 rounded border-slate-300 text-[#004489]"
                  />
                  <span>Acesso ao sistema habilitado</span>
                </label>
              )}

              <div className="flex justify-end gap-2 pt-3 border-t border-slate-200">
                <button
                  type="button"
                  onClick={() => setModalAberto(false)}
                  className="px-4 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-lg bg-[#004489] hover:bg-[#003366] text-white text-xs font-semibold"
                >
                  Salvar Alterações
                </button>
              </div>
            </form>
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
