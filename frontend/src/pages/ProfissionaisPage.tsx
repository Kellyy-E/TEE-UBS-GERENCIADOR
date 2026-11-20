import React, { useState } from 'react';
import {
  CheckCircle2,
  Edit3,
  Plus,
  Search,
  Sun,
  UserPlus,
  X,
  XCircle,
} from 'lucide-react';
import {
  AgendaResponse,
  EspecialidadeSaude,
  LABELS_CLASSIFICACAO,
  LABELS_ESPECIALIDADE,
  MAPA_MODULO_POR_ESPECIALIDADE,
  ModuloAPS,
  ProfissionalSaudeResponse,
  UBSResponse,
} from '../types/backend';

interface ProfissionaisPageProps {
  ubsAtual?: UBSResponse;
  profissionais: ProfissionalSaudeResponse[];
  agendas: AgendaResponse[];
  onCreateProfissional: (
    novo: Omit<
      ProfissionalSaudeResponse,
      'id' | 'created_at' | 'updated_at' | 'cadastrado_por_id'
    > & { senha: string }
  ) => void;
  onUpdateProfissional: (
    id: string,
    dados: Partial<ProfissionalSaudeResponse>
  ) => void;
  onNavigateAgendas: () => void;
}

export const ProfissionaisPage: React.FC<ProfissionaisPageProps> = ({
  ubsAtual,
  profissionais,
  agendas,
  onCreateProfissional,
  onUpdateProfissional,
  onNavigateAgendas,
}) => {
  const profissionaisDaUbs = profissionais.filter(
    (p) => !ubsAtual || p.ubs_id === ubsAtual.id
  );

  const [termoBusca, setTermoBusca] = useState<string>('');
  const [filtroModulo, setFiltroModulo] = useState<'TODOS' | ModuloAPS>(
    'TODOS'
  );
  const [profSelecionadoId, setProfSelecionadoId] = useState<string>(
    profissionaisDaUbs[0]?.id || ''
  );

  // Modal de Cadastro / Edição (POST & PATCH /api/v1/saude/profissionais)
  const [modalAberto, setModalAberto] = useState<boolean>(false);
  const [editandoProf, setEditandoProf] =
    useState<ProfissionalSaudeResponse | null>(null);
  const [nome, setNome] = useState<string>('');
  const [email, setEmail] = useState<string>('');
  const [cpf, setCpf] = useState<string>('');
  const [senha, setSenha] = useState<string>('');
  const [registroConselho, setRegistroConselho] = useState<string>('');
  const [especialidade, setEspecialidade] =
    useState<EspecialidadeSaude>('MEDICINA');
  const [ativo, setAtivo] = useState<boolean>(true);

  const profissionaisFiltrados = profissionaisDaUbs.filter((p) => {
    if (filtroModulo !== 'TODOS' && p.modulo !== filtroModulo) return false;
    if (!termoBusca.trim()) return true;
    const q = termoBusca.toLowerCase();
    return (
      p.nome.toLowerCase().includes(q) ||
      p.cpf.toLowerCase().includes(q) ||
      p.registro_conselho.toLowerCase().includes(q) ||
      LABELS_ESPECIALIDADE[p.especialidade].toLowerCase().includes(q)
    );
  });

  const profDestaque =
    profissionaisFiltrados.find((p) => p.id === profSelecionadoId) ||
    profissionaisFiltrados[0] ||
    null;

  const agendasDoProfDestaque = profDestaque
    ? agendas.filter(
        (a) =>
          a.profissional_saude_id === profDestaque.id &&
          (a.status === 'AGENDA_ABERTA' ||
            a.status === 'CANCELADA_PARCIALMENTE')
      )
    : [];

  const abrirModalNovo = () => {
    setEditandoProf(null);
    setNome('');
    setEmail('');
    setCpf('');
    setSenha('');
    setRegistroConselho('');
    setEspecialidade('MEDICINA');
    setAtivo(true);
    setModalAberto(true);
  };

  const abrirModalEdicao = (prof: ProfissionalSaudeResponse) => {
    setEditandoProf(prof);
    setNome(prof.nome);
    setEmail(prof.email);
    setCpf(prof.cpf);
    setRegistroConselho(prof.registro_conselho);
    setEspecialidade(prof.especialidade);
    setAtivo(prof.ativo);
    setModalAberto(true);
  };

  const handleSalvarProfissional = (e: React.FormEvent) => {
    e.preventDefault();
    const modulo = MAPA_MODULO_POR_ESPECIALIDADE[especialidade];

    if (editandoProf) {
      onUpdateProfissional(editandoProf.id, {
        nome,
        email,
        registro_conselho: registroConselho,
        especialidade,
        modulo,
        ativo,
      });
    } else {
      onCreateProfissional({
        ubs_id: ubsAtual?.id || 'a1b2c3d4-0001-4000-8000-000000000001',
        nome,
        email,
        cpf,
        senha,
        registro_conselho: registroConselho,
        modulo,
        especialidade,
        ativo: true,
      });
    }
    setModalAberto(false);
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      {/* Cabeçalho — Fiel a "Resultado_ Profissional.png" */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Consulta de Cadastro — Profissionais da Saúde
          </h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Busque e gerencie os profissionais do corpo clínico vinculados à
            unidade (
            <code className="font-mono text-xs text-[#004489]">
              /api/v1/saude/profissionais
            </code>
            ).
          </p>
        </div>

        <button
          type="button"
          onClick={abrirModalNovo}
          className="inline-flex items-center gap-2 bg-[#004489] hover:bg-[#003366] text-white font-semibold text-sm px-5 py-2.5 rounded-lg shadow-xs transition-colors"
        >
          <UserPlus className="w-4 h-4" />
          <span>Cadastrar Profissional (RF44)</span>
        </button>
      </div>

      {/* Barra de Busca (Idêntica a Resultado_ Profissional.png) */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-2xs">
        <div className="flex flex-col sm:flex-row sm:items-end gap-3">
          <div className="flex-1">
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Buscar Profissional da Saúde
            </label>
            <input
              type="text"
              value={termoBusca}
              onChange={(e) => setTermoBusca(e.target.value)}
              placeholder="Nome completo, CPF ou Registro Profissional (CRM, COREN, CRO, CRP, CRN)..."
              className="w-full px-4 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#004489]"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Módulo APS
            </label>
            <select
              value={filtroModulo}
              onChange={(e) =>
                setFiltroModulo(e.target.value as 'TODOS' | ModuloAPS)
              }
              className="px-3.5 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#004489]"
            >
              <option value="TODOS">Todos os Módulos</option>
              <option value="ESF">Módulo ESF (Medicina/Enf./Odonto)</option>
              <option value="EMULTI">Módulo eMulti (Psicologia/Nutrição)</option>
            </select>
          </div>

          <button
            type="button"
            className="inline-flex items-center justify-center gap-2 bg-[#004489] hover:bg-[#003366] text-white font-semibold text-sm px-6 py-2.5 rounded-lg transition-colors"
          >
            <Search className="w-4 h-4" />
            <span>Pesquisar</span>
          </button>
        </div>
      </div>

      {/* CARD DE DETALHE DO PROFISSIONAL + DIAS DE AGENDAS ABERTAS (Fiel a Resultado_ Profissional.png) */}
      {profDestaque && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Card Principal do Profissional (2/3) */}
          <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-6 shadow-2xs flex flex-col sm:flex-row gap-6">
            {/* Coluna Avatar & Nome */}
            <div className="sm:w-48 sm:border-r border-slate-200 sm:pr-6 flex flex-col items-center text-center justify-center">
              <div className="w-24 h-24 rounded-2xl bg-[#EEF4FF] border-2 border-blue-200 text-[#004489] font-bold text-2xl flex items-center justify-center shadow-2xs">
                {profDestaque.nome
                  .replace('Dr. ', '')
                  .replace('Dra. ', '')
                  .split(' ')
                  .slice(0, 2)
                  .map((n) => n[0])
                  .join('')}
              </div>
              <h2 className="font-bold text-lg text-slate-900 mt-3 leading-snug">
                {profDestaque.nome}
              </h2>
              <span className="mt-1 inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-100 text-[#004489]">
                Módulo {profDestaque.modulo}
              </span>
              <span
                className={`mt-2 inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                  profDestaque.ativo
                    ? 'bg-emerald-100 text-emerald-800'
                    : 'bg-red-100 text-red-800'
                }`}
              >
                {profDestaque.ativo ? 'Acesso Ativo' : 'Inativo'}
              </span>
            </div>

            {/* Coluna Campos Cadastrais (Exatamente os campos de ProfissionalSaudeResponse) */}
            <div className="flex-1 flex flex-col justify-between">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-y-5 gap-x-6">
                <div>
                  <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                    Especialidade (Seção 3.1)
                  </p>
                  <p className="text-sm font-bold text-slate-900 mt-0.5">
                    {LABELS_ESPECIALIDADE[profDestaque.especialidade]}
                  </p>
                </div>

                <div>
                  <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                    Registro Profissional
                  </p>
                  <p className="text-sm font-bold text-slate-900 mt-0.5">
                    {profDestaque.registro_conselho}
                  </p>
                </div>

                <div>
                  <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                    CPF
                  </p>
                  <p className="text-sm font-bold text-slate-900 mt-0.5">
                    {profDestaque.cpf}
                  </p>
                </div>

                <div>
                  <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                    E-mail de Acesso Web (RF44 / RF45)
                  </p>
                  <p className="text-sm font-bold text-slate-900 mt-0.5 break-all">
                    {profDestaque.email}
                  </p>
                </div>

                <div className="sm:col-span-2">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                    Unidade de Saúde Vinculada (RN01)
                  </p>
                  <p className="text-sm font-bold text-slate-900 mt-0.5">
                    {ubsAtual
                      ? `${ubsAtual.nome} — ${ubsAtual.endereco}, ${ubsAtual.bairro}`
                      : profDestaque.ubs_id}
                  </p>
                </div>
              </div>

              <div className="mt-6 pt-4 border-t border-slate-100 flex items-center justify-end gap-2">
                <button
                  type="button"
                  onClick={() => abrirModalEdicao(profDestaque)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 hover:bg-slate-50 text-xs font-semibold text-slate-700"
                >
                  <Edit3 className="w-3.5 h-3.5" />
                  <span>Editar Cadastro (PATCH)</span>
                </button>
                <button
                  type="button"
                  onClick={() =>
                    onUpdateProfissional(profDestaque.id, {
                      ativo: !profDestaque.ativo,
                    })
                  }
                  className={`px-3.5 py-2 rounded-lg text-xs font-semibold ${
                    profDestaque.ativo
                      ? 'bg-red-50 text-red-700 border border-red-200 hover:bg-red-100'
                      : 'bg-emerald-600 text-white hover:bg-emerald-700'
                  }`}
                >
                  {profDestaque.ativo
                    ? 'Desativar Profissional'
                    : 'Reativar Profissional'}
                </button>
              </div>
            </div>
          </div>

          {/* Card Lateral: Dias de Agendas Abertas (Fiel a Resultado_ Profissional.png) */}
          <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-2xs flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-4">
                <h3 className="font-bold text-[#004489] text-base">
                  Dias de Agendas Abertas
                </h3>
                <button
                  type="button"
                  onClick={onNavigateAgendas}
                  className="text-xs font-semibold text-[#004489] hover:underline"
                >
                  Ver Todas
                </button>
              </div>

              {agendasDoProfDestaque.length === 0 ? (
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-500">
                  Nenhuma agenda aberta para este profissional no momento.
                </div>
              ) : (
                <div className="space-y-3">
                  {agendasDoProfDestaque.map((ag) => (
                    <div
                      key={ag.id}
                      className="p-4 rounded-xl bg-[#EEF4FF] border border-blue-200/70 space-y-1.5"
                    >
                      <p className="text-xs font-bold text-slate-900">
                        Dias: {ag.dias_atendimento.join(', ')}
                      </p>
                      <p className="text-xs text-slate-700 flex items-center gap-1.5">
                        <Sun className="w-3.5 h-3.5 text-[#004489]" />
                        <span>
                          Período: {ag.horario_inicio} - {ag.horario_fim} (
                          {ag.quantidade_vagas} vagas)
                        </span>
                      </p>
                      <p className="text-[11px] font-semibold text-[#004489]">
                        Classificação: {LABELS_CLASSIFICACAO[ag.classificacao]}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <p className="text-[11px] text-slate-400 mt-4 font-mono">
              Sincronizado via RabbitMQ (saude.profissional_desativado)
            </p>
          </div>
        </div>
      )}

      {/* TABELA DO CORPO CLÍNICO DA UNIDADE (Substituindo Histórico de Atendimentos, que não pertence ao back atual) */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-2xs overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
          <div>
            <h3 className="font-bold text-slate-900 text-base">
              Corpo Clínico Cadastrado na UBS
            </h3>
            <p className="text-xs text-slate-500">
              Selecione um profissional na tabela para visualizar sua ficha
              detalhada acima.
            </p>
          </div>
          <span className="text-xs font-semibold text-slate-500">
            Exibindo {profissionaisFiltrados.length} profissional(is)
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50/80 border-b border-slate-200 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                <th className="py-3.5 px-6">Nome / E-mail</th>
                <th className="py-3.5 px-4">Módulo APS</th>
                <th className="py-3.5 px-4">Especialidade</th>
                <th className="py-3.5 px-4">Registro Conselho</th>
                <th className="py-3.5 px-4">Status</th>
                <th className="py-3.5 px-6 text-right">Ação</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 text-sm">
              {profissionaisFiltrados.map((p) => {
                const selecionado = profDestaque?.id === p.id;
                return (
                  <tr
                    key={p.id}
                    onClick={() => setProfSelecionadoId(p.id)}
                    className={`cursor-pointer transition-colors ${
                      selecionado ? 'bg-blue-50/70' : 'hover:bg-slate-50'
                    }`}
                  >
                    <td className="py-3.5 px-6">
                      <div className="font-bold text-slate-900">{p.nome}</div>
                      <div className="text-xs text-slate-500">{p.email}</div>
                    </td>
                    <td className="py-3.5 px-4">
                      <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-100 text-[#004489]">
                        {p.modulo}
                      </span>
                    </td>
                    <td className="py-3.5 px-4 font-medium text-slate-700">
                      {LABELS_ESPECIALIDADE[p.especialidade]}
                    </td>
                    <td className="py-3.5 px-4 text-slate-600 text-xs font-mono">
                      {p.registro_conselho}
                    </td>
                    <td className="py-3.5 px-4">
                      {p.ativo ? (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">
                          <CheckCircle2 className="w-3.5 h-3.5" />
                          Ativo
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-red-100 text-red-800">
                          <XCircle className="w-3.5 h-3.5" />
                          Inativo
                        </span>
                      )}
                    </td>
                    <td className="py-3.5 px-6 text-right">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setProfSelecionadoId(p.id);
                        }}
                        className="text-xs font-bold text-[#004489] hover:underline"
                      >
                        Visualizar
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* MODAL DE CADASTRO / EDIÇÃO DE PROFISSIONAL DA SAÚDE */}
      {modalAberto && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="w-full max-w-lg bg-white rounded-xl shadow-xl overflow-hidden border border-slate-200">
            <div className="bg-[#004489] text-white px-6 py-4 flex items-center justify-between">
              <h3 className="font-bold text-base">
                {editandoProf
                  ? 'Editar Profissional da Saúde (PATCH /api/v1/saude/profissionais/{id})'
                  : 'Cadastrar Profissional da Saúde (POST /api/v1/saude/profissionais)'}
              </h3>
              <button
                type="button"
                onClick={() => setModalAberto(false)}
                className="text-white/80 hover:text-white"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleSalvarProfissional} className="p-6 space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Nome Completo
                </label>
                <input
                  type="text"
                  required
                  value={nome}
                  onChange={(e) => setNome(e.target.value)}
                  placeholder="Ex: Dra. Mariana Silva"
                  className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-lg"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    CPF
                  </label>
                  <input
                    type="text"
                    required
                    disabled={!!editandoProf}
                    value={cpf}
                    onChange={(e) => setCpf(e.target.value)}
                    placeholder="000.000.000-00"
                    className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-lg disabled:bg-slate-100"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Registro no Conselho
                  </label>
                  <input
                    type="text"
                    required
                    value={registroConselho}
                    onChange={(e) => setRegistroConselho(e.target.value)}
                    placeholder="Ex: CRM-PI 12345"
                    className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-lg"
                  />
                </div>
              </div>

              {!editandoProf && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Senha inicial (mínimo 6 caracteres)</label>
                  <input type="password" minLength={6} required value={senha} onChange={(e) => setSenha(e.target.value)} className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-lg" />
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Especialidade (Seção 3.1)
                  </label>
                  <select
                    value={especialidade}
                    onChange={(e) =>
                      setEspecialidade(e.target.value as EspecialidadeSaude)
                    }
                    className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-lg"
                  >
                    <option value="MEDICINA">Clínica Médica (ESF)</option>
                    <option value="ENFERMAGEM">Enfermagem (ESF)</option>
                    <option value="ODONTOLOGIA">Odontologia (ESF/eSB)</option>
                    <option value="PSICOLOGIA">Psicologia (eMulti)</option>
                    <option value="NUTRICAO">Nutrição (eMulti)</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Módulo APS Vinculado
                  </label>
                  <input
                    type="text"
                    readOnly
                    value={`Módulo ${MAPA_MODULO_POR_ESPECIALIDADE[especialidade]}`}
                    className="w-full px-3.5 py-2 text-sm bg-slate-100 border border-slate-200 rounded-lg font-semibold text-[#004489]"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  E-mail Institucional (RF44 / RF45)
                </label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="profissional@ubscentral.gov.br"
                  className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-lg"
                />
              </div>

              {!editandoProf && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Senha Inicial de Acesso Web (RF44)
                  </label>
                  <input
                    type="password"
                    required
                    defaultValue="123456"
                    className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-lg"
                  />
                </div>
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
                  Salvar Profissional
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
