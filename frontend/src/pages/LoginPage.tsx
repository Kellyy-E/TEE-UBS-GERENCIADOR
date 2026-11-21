import React, { useState } from 'react';
import { Lock, Mail, ShieldPlus } from 'lucide-react';
import { api, authToken } from '../services/api.ts';
import { RoleGestao } from '../types/backend';

interface LoginPageProps {
  onLoginSuccess: (user: {
    id: string;
    nome: string;
    email: string;
    role: RoleGestao;
    ubs_id?: string | null;
  }) => void;
}

export const LoginPage: React.FC<LoginPageProps> = ({ onLoginSuccess }) => {
  const [email, setEmail] = useState('');
  const [senha, setSenha] = useState('');
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErro(null);
    setCarregando(true);
    try {
      const result = await api.login(email.trim(), senha);
      authToken.set(result.access_token);

      const id: string = result.user_id;
      const role: RoleGestao = result.role;
      const ubs_id: string | null = result.ubs_id ?? null;

      let nome = email.trim();
      try {
        const lista = await api.listFuncionarios();
        nome = lista.find((item) => String(item.id) === String(id))?.nome ?? nome;
      } catch {
        // Sem permissão de listagem: usa o e-mail como nome.
      }

      await onLoginSuccess({ id, nome, email: email.trim(), role, ubs_id });
    } catch (error) {
      authToken.clear();
      setErro(error instanceof Error ? error.message : 'Não foi possível realizar o login.');
    } finally {
      setCarregando(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#EEF4FF] flex items-center justify-center p-6">
      <div className="w-full max-w-md bg-white rounded-2xl shadow-lg border border-slate-200 overflow-hidden">
        {/* Cabeçalho Azul UBS */}
        <div className="bg-[#004489] px-8 py-7 text-white flex items-center gap-4">
          <div className="w-12 h-12 rounded-xl bg-white/15 flex items-center justify-center">
            <ShieldPlus className="w-7 h-7 text-[#7CE7AC]" />
          </div>
          <div>
            <h1 className="text-xl font-bold">UBS Central</h1>
            <p className="text-xs text-blue-100">
              Sistema de Gerenciamento de Atendimentos em UBS
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="p-8 space-y-5">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Acesso ao Sistema
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Informe suas credenciais institucionais para continuar.
            </p>
          </div>

          {erro && (
            <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700 font-medium">
              {erro}
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              E-mail Institucional
            </label>
            <div className="relative">
              <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full pl-10 pr-4 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#004489]"
                placeholder="usuario@ubscentral.gov.br"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Senha
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
              <input
                type="password"
                required
                value={senha}
                onChange={(e) => setSenha(e.target.value)}
                placeholder="••••••••"
                className="w-full pl-10 pr-4 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#004489]"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={carregando}
            className="w-full disabled:opacity-60 py-2.5 px-4 bg-[#004489] hover:bg-[#003366] text-white font-semibold text-sm rounded-lg shadow-sm transition-colors"
          >
            {carregando ? 'Entrando...' : 'Entrar no Sistema'}
          </button>
        </form>
      </div>
    </div>
  );
};
