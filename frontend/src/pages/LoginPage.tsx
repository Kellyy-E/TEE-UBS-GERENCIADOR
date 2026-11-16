import React, { useState } from 'react';
import { Lock, Mail, ShieldPlus, UserCheck } from 'lucide-react';
import {
  ProfissionalGestaoResponse,
  ProfissionalSaudeResponse,
  RoleGestao,
} from '../types/backend';

interface LoginPageProps {
  funcionarios: ProfissionalGestaoResponse[];
  profissionaisSaude: ProfissionalSaudeResponse[];
  onLoginSuccess: (user: {
    id: string;
    nome: string;
    email: string;
    role: RoleGestao;
    ubs_id?: string | null;
  }) => void;
}

export const LoginPage: React.FC<LoginPageProps> = ({
  funcionarios,
  profissionaisSaude,
  onLoginSuccess,
}) => {
  const [tipoAcesso, setTipoAcesso] = useState<'GESTAO' | 'SAUDE'>('GESTAO');
  const [email, setEmail] = useState('eurikelly.gestao@ubscentral.gov.br');
  const [senha, setSenha] = useState('123456');
  const [erro, setErro] = useState<string | null>(null);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setErro(null);

    if (tipoAcesso === 'GESTAO') {
      // Simula POST /api/v1/auth/login (ms-gestao)
      const user = funcionarios.find(
        (f) => f.email.toLowerCase() === email.trim().toLowerCase()
      );
      if (!user) {
        setErro('E-mail não encontrado em ms-gestao.');
        return;
      }
      if (!user.ativo) {
        setErro('Conta de profissional da gestão inativa (RF38).');
        return;
      }
      onLoginSuccess({
        id: user.id,
        nome: user.nome,
        email: user.email,
        role: user.role,
        ubs_id: user.ubs_id,
      });
    } else {
      // Simula POST /api/v1/saude/auth/login (ms-saude - RF45)
      const prof = profissionaisSaude.find(
        (p) => p.email.toLowerCase() === email.trim().toLowerCase()
      );
      if (!prof) {
        setErro('E-mail não encontrado em ms-saude.');
        return;
      }
      if (!prof.ativo) {
        setErro('Acesso do profissional da saúde encontra-se inativo.');
        return;
      }
      onLoginSuccess({
        id: prof.id,
        nome: prof.nome,
        email: prof.email,
        role: 'PROFISSIONAL_SAUDE',
        ubs_id: prof.ubs_id,
      });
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
          {/* Seletor de Rota de Autenticação */}
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
              Módulo de Autenticação
            </label>
            <div className="grid grid-cols-2 gap-2 p-1 bg-slate-100 rounded-lg">
              <button
                type="button"
                onClick={() => {
                  setTipoAcesso('GESTAO');
                  setEmail('eurikelly.gestao@ubscentral.gov.br');
                  setErro(null);
                }}
                className={`py-2 px-3 rounded-md text-xs font-semibold transition-all ${
                  tipoAcesso === 'GESTAO'
                    ? 'bg-[#004489] text-white shadow-xs'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                Gestão / Admin (ms-gestao)
              </button>
              <button
                type="button"
                onClick={() => {
                  setTipoAcesso('SAUDE');
                  setEmail('mariana.silva@ubscentral.gov.br');
                  setErro(null);
                }}
                className={`py-2 px-3 rounded-md text-xs font-semibold transition-all ${
                  tipoAcesso === 'SAUDE'
                    ? 'bg-[#004489] text-white shadow-xs'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                Corpo Clínico (ms-saude)
              </button>
            </div>
            <p className="mt-1.5 text-[11px] text-slate-500 font-mono">
              Rota:{' '}
              {tipoAcesso === 'GESTAO'
                ? 'POST /api/v1/auth/login (:8001)'
                : 'POST /api/v1/saude/auth/login (:8003)'}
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
                className="w-full pl-10 pr-4 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#004489]"
              />
            </div>
          </div>

          <button
            type="submit"
            className="w-full py-2.5 px-4 bg-[#004489] hover:bg-[#003366] text-white font-semibold text-sm rounded-lg shadow-sm transition-colors"
          >
            Entrar no Sistema
          </button>

          {/* Atalhos rápidos de perfis para teste do protótipo */}
          <div className="pt-4 border-t border-slate-200">
            <p className="text-xs font-semibold text-slate-500 mb-2 flex items-center gap-1.5">
              <UserCheck className="w-3.5 h-3.5" />
              Acesso rápido para demonstração (Perfis do Back-end):
            </p>
            <div className="space-y-1.5">
              <button
                type="button"
                onClick={() => {
                  setTipoAcesso('GESTAO');
                  setEmail('admin@ufpi.edu.br');
                }}
                className="w-full text-left px-3 py-1.5 rounded-md bg-slate-50 hover:bg-blue-50 text-xs text-slate-700 flex justify-between items-center border border-slate-200"
              >
                <span>
                  <strong>ADMIN Raiz</strong> (Fase 1 e 2)
                </span>
                <span className="font-mono text-[11px] text-[#004489]">
                  admin@ufpi.edu.br
                </span>
              </button>
              <button
                type="button"
                onClick={() => {
                  setTipoAcesso('GESTAO');
                  setEmail('eurikelly.gestao@ubscentral.gov.br');
                }}
                className="w-full text-left px-3 py-1.5 rounded-md bg-slate-50 hover:bg-blue-50 text-xs text-slate-700 flex justify-between items-center border border-slate-200"
              >
                <span>
                  <strong>Funcionário da UBS</strong> (Fase 3)
                </span>
                <span className="font-mono text-[11px] text-[#004489]">
                  eurikelly.gestao@...
                </span>
              </button>
              <button
                type="button"
                onClick={() => {
                  setTipoAcesso('SAUDE');
                  setEmail('mariana.silva@ubscentral.gov.br');
                }}
                className="w-full text-left px-3 py-1.5 rounded-md bg-slate-50 hover:bg-blue-50 text-xs text-slate-700 flex justify-between items-center border border-slate-200"
              >
                <span>
                  <strong>Profissional da Saúde</strong> (RF45)
                </span>
                <span className="font-mono text-[11px] text-[#004489]">
                  mariana.silva@...
                </span>
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
};
