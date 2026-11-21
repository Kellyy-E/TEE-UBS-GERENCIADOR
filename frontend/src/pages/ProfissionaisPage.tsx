import React, { useState } from 'react';
import {
  CheckCircle2,
  Edit3,
  Link2,
  Lock,
  Search,
  Sun,
  UserPlus,
  X,
  XCircle,
} from 'lucide-react';
import { ConfirmModal } from '../components/ConfirmModal';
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

type FiltroVinculo = 'TODOS' | 'MINHA_UBS' | 'SEM_UBS' | 'OUTRA_UBS' | 'VINCULADOS';

interface ProfissionaisPageProps {
  ubsAtual?: UBSResponse;
  ubsList: UBSResponse[];
  profissionais: ProfissionalSaudeResponse[];
  agendas: AgendaResponse[];
  isAdmin: boolean;
  onCreateProfissional: (
    novo: Omit<
      ProfissionalSaudeResponse,
      'id' | 'created_at' | 'updated_at' | 'cadastrado_por_id'
    >
  ) => Promise<void> | void;
  onUpdateProfissional: (
    id: string,
    dados: Partial<ProfissionalSaudeResponse>
  ) => Promise<void> | void;
  onLinkProfissional: (id: string) => Promise<void> | void;
  onNavigateAgendas: () => void;
}

export const ProfissionaisPage: React.FC<ProfissionaisPageProps> = ({
  ubsAtual,
  ubsList,
  profissionais,
  agendas,
  isAdmin,
  onCreateProfissional,
  onUpdateProfissional,
  onLinkProfissional,
  onNavigateAgendas,
}) => {
  const [termoBusca, setTermoBusca] = useState<string>('');
  const [filtroModulo, setFiltroModulo] = useState<'TODOS' | ModuloAPS>('TODOS');
  const [filtroVinculo, setFiltroVinculo] = useState<FiltroVinculo>('TODOS');
  const [profSelecionadoId, setProfSelecionadoId] = useState<string>(
    profissionais[0]?.id || ''
  );

  // Modal de Cadastro / Edição
  const [modalAberto, setModalAberto] = useState<boolean>(false);
  const [editandoProf, setEditandoProf] =
    useState<ProfissionalSaudeResponse | null>(null);
  const [nome, setNome] = useState<string>('');
  const [cpf, setCpf] = useState<string>('');
  const [registroConselho, setRegistroConselho] = useState<string>('');
  const [especialidade, setEspecialidade] =
    useState<EspecialidadeSaude>('MEDICINA');
  const [ubsIdForm, setUbsIdForm] = useState<string>('');
  const [ativo, setAtivo] = useState<boolean>(true);
  const [erroModal, setErroModal] = useState<string | null>(null);
  const [salvando, setSalvando] = useState<boolean>(false);
  const [erroAcao, setErroAcao] = useState<string | null>(null);
  const [confirmacao, setConfirmacao] = useState<{
    title: string;
    message: string;
    confirmLabel: string;
    variant: 'primary' | 'danger' | 'success';
    onConfirm: () => Promise<void> | void;
  } | null>(null);

  const obterNomeUbs = (ubsId: string | null) => {
    if (!ubsId) return null;
    const encontrada = ubsList.find((u) => u.id === ubsId);
    return encontrada ? encontrada.nome : 'Outra UBS';
  };

  const statusVinculo = (p: ProfissionalSaudeResponse): 'LIVRE' | 'MINHA_UBS' | 'BLOQUEADO' => {
    if (!p.ubs_id) return 'LIVRE';
    if (ubsAtual && p.ubs_id === ubsAtual.id) return 'MINHA_UBS';
    return 'BLOQUEADO';
  };

  const profissionaisFiltrados = profissionais.filter((p) => {
    if (filtroModulo !== 'TODOS' && p.modulo !== filtroModulo) return false;

    if (isAdmin) {
      if (filtroVinculo === 'SEM_UBS' && p.ubs_id !== null) return false;
      if (filtroVinculo === 'VINCULADOS' && p.ubs_id === null) return false;
    } else {
      const st = statusVinculo(p);
      if (filtroVinculo === 'MINHA_UBS' && st !== 'MINHA_UBS') return false;
      if (filtroVinculo === 'SEM_UBS' && st !== 'LIVRE') return false;
      if (filtroVinculo === 'OUTRA_UBS' && st !== 'BLOQUEADO') return false;
    }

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
    setCpf('');
    setRegistroConselho('');
    setEspecialidade('MEDICINA');
    setUbsIdForm(isAdmin ? '' : ubsAtual?.id || '');
    setAtivo(true);
    setErroModal(null);
    setModalAberto(true);
  };

  const abrirModalEdicao = (prof: ProfissionalSaudeResponse) => {
    setEditandoProf(prof);
    setNome(prof.nome);
    setCpf(prof.cpf);
    setRegistroConselho(prof.registro_conselho);
    setEspecialidade(prof.especialidade);
    setUbsIdForm(prof.ubs_id || '');
    setAtivo(prof.ativo);
    setErroModal(null);
    setModalAberto(true);
  };

  const executarSalvarProfissional = async () => {
    setErroModal(null);
    setSalvando(true);
    const modulo = MAPA_MODULO_POR_ESPECIALIDADE[especialidade];

    try {
      if (editandoProf) {
        const payload: Partial<ProfissionalSaudeResponse> = {
          nome,
          registro_conselho: registroConselho,
          especialidade,
          modulo,
          ativo,
        };
        if (isAdmin) {
          payload.ubs_id = ubsIdForm ? ubsIdForm : null;
        }
        await onUpdateProfissional(editandoProf.id, payload);
      } else {
        await onCreateProfissional({
          ubs_id: isAdmin ? (ubsIdForm ? ubsIdForm : null) : ubsAtual?.id || null,
          nome,
          cpf,
          registro_conselho: registroConselho,
          modulo,
          especialidade,
          ativo: true,
        });
      }
      setConfirmacao(null);
      setModalAberto(false);
    } catch (error) {
      setConfirmacao(null);
      setErroModal(
        error instanceof Error
          ? error.message
          : 'Não foi possível salvar o profissional.'
      );
    } finally {
      setSalvando(false);
    }
  };

  const handleSalvarProfissional = (e: React.FormEvent) => {
    e.preventDefault();
    if (!editandoProf) {
      setConfirmacao({
        title: 'Confirmar cadastro de profissional',
        message: `Deseja realmente cadastrar "${nome}" (${LABELS_ESPECIALIDADE[especialidade]})?`,
        confirmLabel: 'Sim, cadastrar',
        variant: 'primary',
        onConfirm: executarSalvarProfissional,
      });
      return;
    }
    executarSalvarProfissional();
  };

  const solicitarAlternarStatus = (prof: ProfissionalSaudeResponse) => {
    const vaiAtivar = !prof.ativo;
    setConfirmacao({
      title: vaiAtivar
        ? 'Confirmar reativação do profissional'
        : 'Confirmar desativação do profissional',
      message: vaiAtivar
        ? `Deseja realmente reativar o profissional "${prof.nome}"?`
        : `Deseja realmente desativar o profissional "${prof.nome}"? As agendas abertas vinculadas a ele serão canceladas.`,
      confirmLabel: vaiAtivar ? 'Sim, reativar' : 'Sim, desativar',
      variant: vaiAtivar ? 'success' : 'danger',
      onConfirm: async () => {
        setSalvando(true);
        try {
          await onUpdateProfissional(prof.id, { ativo: vaiAtivar });
          setConfirmacao(null);
        } catch (error) {
          setConfirmacao(null);
          setErroAcao(
            error instanceof Error
              ? error.message
              : 'Não foi possível alterar o status do profissional.'
          );
        } finally {
          setSalvando(false);
        }
      },
    });
  };

  const handleVincular = (prof: ProfissionalSaudeResponse) => {
    setConfirmacao({
      title: 'Confirmar vínculo à UBS',
      message: `Deseja realmente vincular "${prof.nome}" à unidade ${ubsAtual ? `"${ubsAtual.nome}"` : 'atual'}?`,
      confirmLabel: 'Sim, vincular',
      variant: 'primary',
      onConfirm: async () => {
        setErroAcao(null);
        setSalvando(true);
        try {
          await onLinkProfissional(prof.id);
          setConfirmacao(null);
        } catch (error) {
          setConfirmacao(null);
          setErroAcao(
            error instanceof Error
              ? error.message
              : 'Não foi possível vincular o profissional.'
          );
        } finally {
          setSalvando(false);
        }
      },
    });
  };

  const destaqueStatus = profDestaque ? statusVinculo(profDestaque) : null;
  const podeEditarDestaque =
    isAdmin || destaqueStatus === 'MINHA_UBS';

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      {/* Cabeçalho */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Consulta de Cadastro — Profissionais da Saúde
          </h1>
          <p className="text-sm text-slate-500 mt-0.5">
            {isAdmin
              ? 'Cadastre e gerencie profissionais da saúde com ou sem vínculo inicial a uma UBS.'
              : 'Pesquise profissionais da saúde, gerencie o corpo clínico da sua unidade ou vincule profissionais disponíveis.'}
          </p>
        </div>

        <button
          type="button"
          onClick={abrirModalNovo}
          className="inline-flex items-center gap-2 bg-[#004489] hover:bg-[#003366] text-white font-semibold text-sm px-5 py-2.5 rounded-lg shadow-xs transition-colors"
        >
          <UserPlus className="w-4 h-4" />
          <span>Cadastrar Profissional</span>
        </button>
      </div>

      {erroAcao && (
        <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 flex items-center justify-between text-xs text-red-700 font-medium">
          <span>{erroAcao}</span>
          <button
            type="button"
            onClick={() => setErroAcao(null)}
            className="text-red-500 hover:text-red-800"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Barra de Busca e Filtros */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-2xs">
        <div className="flex flex-col md:flex-row md:items-end gap-3">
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
              Vínculo UBS
            </label>
            <select
              value={filtroVinculo}
              onChange={(e) =>
                setFiltroVinculo(e.target.value as FiltroVinculo)
              }
              className="px-3.5 py-2.5 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#004489]"
            >
              <option value="TODOS">Todos os Profissionais</option>
              {isAdmin ? (
                <>
                  <option value="SEM_UBS">Sem UBS (Disponíveis)</option>
                  <option value="VINCULADOS">Vinculados a uma UBS</option>
                </>
              ) : (
                <>
                  <option value="MINHA_UBS">Da minha UBS</option>
                  <option value="SEM_UBS">Disponíveis para vincular</option>
                  <option value="OUTRA_UBS">Outra UBS (Bloqueados)</option>
                </>
              )}
            </select>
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

      {/* CARD DE DETALHE DO PROFISSIONAL + DIAS DE AGENDAS ABERTAS */}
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
                {profDestaque.ativo ? 'Ativo' : 'Inativo'}
              </span>
            </div>

            {/* Coluna Campos Cadastrais */}
            <div className="flex-1 flex flex-col justify-between">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-y-5 gap-x-6">
                <div>
                  <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                    Especialidade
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

                <div className="sm:col-span-2">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                    Unidade de Saúde Vinculada
                  </p>
                  {profDestaque.ubs_id ? (
                    <p className="text-sm font-bold text-slate-900 mt-0.5 flex items-center gap-2">
                      <span>{obterNomeUbs(profDestaque.ubs_id)}</span>
                      {!isAdmin && destaqueStatus === 'BLOQUEADO' && (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-slate-200 text-slate-700">
                          <Lock className="w-3 h-3" />
                          Bloqueado para vínculo
                        </span>
                      )}
                    </p>
                  ) : (
                    <p className="text-sm font-semibold text-amber-700 mt-0.5">
                      Sem UBS vinculada (Disponível para vínculo)
                    </p>
                  )}
                </div>
              </div>

              <div className="mt-6 pt-4 border-t border-slate-100 flex flex-wrap items-center justify-end gap-2">
                {!isAdmin && destaqueStatus === 'LIVRE' && (
                  <button
                    type="button"
                    onClick={() => handleVincular(profDestaque)}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#004489] hover:bg-[#003366] text-white text-xs font-semibold"
                  >
                    <Link2 className="w-3.5 h-3.5" />
                    <span>Vincular à minha UBS</span>
                  </button>
                )}

                {!isAdmin && destaqueStatus === 'BLOQUEADO' && (
                  <span className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-slate-100 border border-slate-200 text-xs font-semibold text-slate-500">
                    <Lock className="w-3.5 h-3.5" />
                    <span>Bloqueado — Vinculado a outra UBS</span>
                  </span>
                )}

                {podeEditarDestaque && (
                  <>
                    <button
                      type="button"
                      onClick={() => abrirModalEdicao(profDestaque)}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 hover:bg-slate-50 text-xs font-semibold text-slate-700"
                    >
                      <Edit3 className="w-3.5 h-3.5" />
                      <span>Editar Cadastro</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => solicitarAlternarStatus(profDestaque)}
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
                  </>
                )}
              </div>
            </div>
          </div>

          {/* Card Lateral: Dias de Agendas Abertas */}
          <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-2xs flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-4">
                <h3 className="font-bold text-[#004489] text-base">
                  Dias de Agendas Abertas
                </h3>
                {!isAdmin && (
                  <button
                    type="button"
                    onClick={onNavigateAgendas}
                    className="text-xs font-semibold text-[#004489] hover:underline"
                  >
                    Ver Todas
                  </button>
                )}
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
          </div>
        </div>
      )}

      {/* TABELA DO CORPO CLÍNICO */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-2xs overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
          <div>
            <h3 className="font-bold text-slate-900 text-base">
              Profissionais da Saúde Cadastrados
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
                <th className="py-3.5 px-6">Nome / CPF</th>
                <th className="py-3.5 px-4">Módulo / Especialidade</th>
                <th className="py-3.5 px-4">Registro Conselho</th>
                <th className="py-3.5 px-4">Vínculo UBS</th>
                <th className="py-3.5 px-4">Status</th>
                <th className="py-3.5 px-6 text-right">Ação</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 text-sm">
              {profissionaisFiltrados.map((p) => {
                const selecionado = profDestaque?.id === p.id;
                const st = statusVinculo(p);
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
                      <div className="text-xs text-slate-500">{p.cpf}</div>
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="font-medium text-slate-700">
                        {LABELS_ESPECIALIDADE[p.especialidade]}
                      </div>
                      <span className="inline-block mt-0.5 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-blue-100 text-[#004489]">
                        {p.modulo}
                      </span>
                    </td>
                    <td className="py-3.5 px-4 text-slate-600 text-xs font-mono">
                      {p.registro_conselho}
                    </td>
                    <td className="py-3.5 px-4">
                      {!p.ubs_id ? (
                        <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-800">
                          Disponível (Sem UBS)
                        </span>
                      ) : !isAdmin && st === 'BLOQUEADO' ? (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-slate-200 text-slate-700">
                          <Lock className="w-3 h-3" />
                          Bloqueado ({obterNomeUbs(p.ubs_id)})
                        </span>
                      ) : (
                        <span className="text-xs font-medium text-slate-700">
                          {obterNomeUbs(p.ubs_id)}
                        </span>
                      )}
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
                    <td className="py-3.5 px-6 text-right space-x-2">
                      {!isAdmin && st === 'LIVRE' && (
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            handleVincular(p);
                          }}
                          className="inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-[#004489] hover:bg-[#003366] text-white text-xs font-semibold"
                        >
                          <Link2 className="w-3 h-3" />
                          Vincular
                        </button>
                      )}
                      {!isAdmin && st === 'BLOQUEADO' && (
                        <button
                          type="button"
                          disabled
                          className="inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-slate-100 text-slate-400 text-xs font-semibold cursor-not-allowed"
                        >
                          <Lock className="w-3 h-3" />
                          Bloqueado
                        </button>
                      )}
                      {(isAdmin || st === 'MINHA_UBS') && (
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
                      )}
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
                  ? 'Editar Profissional da Saúde'
                  : 'Cadastrar Profissional da Saúde'}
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
              {erroModal && (
                <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700 font-medium">
                  {erroModal}
                </div>
              )}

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

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Especialidade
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

              {isAdmin && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Unidade Básica de Saúde (Opcional)
                  </label>
                  <select
                    value={ubsIdForm}
                    onChange={(e) => setUbsIdForm(e.target.value)}
                    className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-lg"
                  >
                    <option value="">
                      Sem vínculo no momento (Disponível para UBS)
                    </option>
                    {ubsList
                      .filter((u) => u.ativa)
                      .map((u) => (
                        <option key={u.id} value={u.id}>
                          {u.nome} (CNES {u.cnes})
                        </option>
                      ))}
                  </select>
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
                  disabled={salvando}
                  className="px-5 py-2 rounded-lg bg-[#004489] hover:bg-[#003366] disabled:opacity-60 text-white text-xs font-semibold"
                >
                  {salvando ? 'Salvando...' : 'Salvar Profissional'}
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
        loading={salvando}
        onConfirm={() => confirmacao?.onConfirm()}
        onCancel={() => setConfirmacao(null)}
      />
    </div>
  );
};
