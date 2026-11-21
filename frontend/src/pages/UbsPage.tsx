import React, { useState } from 'react';
import {
  Building2,
  CheckCircle2,
  Edit3,
  MapPin,
  Phone,
  Plus,
  X,
  XCircle,
} from 'lucide-react';
import { ConfirmModal } from '../components/ConfirmModal';
import { UBSResponse } from '../types/backend';

const DIAS_SEMANA = ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb'] as const;
type DiaUbs = (typeof DIAS_SEMANA)[number];
const DIAS_PADRAO: DiaUbs[] = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex'];

const normalizarDia = (texto: string): DiaUbs | null => {
  const limpo = texto
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .slice(0, 3);
  const mapa: Record<string, DiaUbs> = {
    dom: 'Dom',
    seg: 'Seg',
    ter: 'Ter',
    qua: 'Qua',
    qui: 'Qui',
    sex: 'Sex',
    sab: 'Sáb',
  };
  return mapa[limpo] ?? null;
};

const formatarDias = (dias: DiaUbs[]): string => {
  const ordenados = DIAS_SEMANA.filter((d) => dias.includes(d));
  if (ordenados.length === 0) return '';
  if (ordenados.length >= 3) {
    const indices = ordenados.map((d) => DIAS_SEMANA.indexOf(d));
    const consecutivo = indices.every(
      (idx, i) => i === 0 || idx === indices[i - 1] + 1
    );
    if (consecutivo) {
      return `${ordenados[0]}-${ordenados[ordenados.length - 1]}`;
    }
  }
  return ordenados.join(', ');
};

const formatarHorarioFuncionamento = (
  dias: DiaUbs[],
  abertura: string,
  fechamento: string
): string => `${formatarDias(dias)} • ${abertura} às ${fechamento}`;

const parseHorarioFuncionamento = (
  texto: string
): { dias: DiaUbs[]; abertura: string; fechamento: string } => {
  const horas = texto.match(/\d{2}:\d{2}/g);
  const abertura = horas?.[0] ?? '07:00';
  const fechamento = horas?.[1] ?? '17:00';

  const intervalo = texto.match(
    /(dom|seg|ter|qua|qui|sex|s[aá]b)\s*(?:-|a|às)\s*(dom|seg|ter|qua|qui|sex|s[aá]b)/i
  );
  if (intervalo) {
    const ini = normalizarDia(intervalo[1]);
    const fim = normalizarDia(intervalo[2]);
    if (ini && fim) {
      const iIni = DIAS_SEMANA.indexOf(ini);
      const iFim = DIAS_SEMANA.indexOf(fim);
      if (iIni <= iFim) {
        return {
          dias: DIAS_SEMANA.slice(iIni, iFim + 1) as DiaUbs[],
          abertura,
          fechamento,
        };
      }
    }
  }

  const encontrados = texto.match(/(dom|seg|ter|qua|qui|sex|s[aá]b)/gi);
  if (encontrados && encontrados.length > 0) {
    const unicos = Array.from(
      new Set(
        encontrados
          .map((d) => normalizarDia(d))
          .filter((d): d is DiaUbs => d !== null)
      )
    );
    if (unicos.length > 0) {
      return { dias: unicos, abertura, fechamento };
    }
  }

  return { dias: [...DIAS_PADRAO], abertura, fechamento };
};

interface UbsPageProps {
  ubsList: UBSResponse[];
  onCreateUbs: (
    nova: Omit<UBSResponse, 'id' | 'created_at' | 'updated_at' | 'ativa'>
  ) => void;
  onUpdateUbs: (id: string, dados: Partial<UBSResponse>) => void;
}

export const UbsPage: React.FC<UbsPageProps> = ({
  ubsList,
  onCreateUbs,
  onUpdateUbs,
}) => {
  const [modalAberto, setModalAberto] = useState<boolean>(false);
  const [editandoUbs, setEditandoUbs] = useState<UBSResponse | null>(null);

  const [cnes, setCnes] = useState<string>('');
  const [nome, setNome] = useState<string>('');
  const [endereco, setEndereco] = useState<string>('');
  const [bairro, setBairro] = useState<string>('');
  const [cidade, setCidade] = useState<string>('Picos');
  const [uf, setUf] = useState<string>('PI');
  const [telefone, setTelefone] = useState<string>('');
  const [diasFuncionamento, setDiasFuncionamento] = useState<DiaUbs[]>([
    ...DIAS_PADRAO,
  ]);
  const [horarioAbertura, setHorarioAbertura] = useState<string>('07:00');
  const [horarioFechamento, setHorarioFechamento] = useState<string>('17:00');
  const [ativa, setAtiva] = useState<boolean>(true);
  const [confirmacao, setConfirmacao] = useState<{
    title: string;
    message: string;
    confirmLabel: string;
    variant: 'primary' | 'danger' | 'success';
    onConfirm: () => void;
  } | null>(null);

  const toggleDia = (dia: DiaUbs) => {
    setDiasFuncionamento((prev) =>
      prev.includes(dia) ? prev.filter((d) => d !== dia) : [...prev, dia]
    );
  };

  const abrirModalNova = () => {
    setEditandoUbs(null);
    setCnes('');
    setNome('');
    setEndereco('');
    setBairro('');
    setCidade('Picos');
    setUf('PI');
    setTelefone('');
    setDiasFuncionamento([...DIAS_PADRAO]);
    setHorarioAbertura('07:00');
    setHorarioFechamento('17:00');
    setAtiva(true);
    setModalAberto(true);
  };

  const abrirModalEdicao = (u: UBSResponse) => {
    const parsed = parseHorarioFuncionamento(u.horario_funcionamento);
    setEditandoUbs(u);
    setCnes(u.cnes);
    setNome(u.nome);
    setEndereco(u.endereco);
    setBairro(u.bairro);
    setCidade(u.cidade);
    setUf(u.uf);
    setTelefone(u.telefone || '');
    setDiasFuncionamento(parsed.dias);
    setHorarioAbertura(parsed.abertura);
    setHorarioFechamento(parsed.fechamento);
    setAtiva(u.ativa);
    setModalAberto(true);
  };

  const handleSalvar = (e: React.FormEvent) => {
    e.preventDefault();
    if (diasFuncionamento.length === 0) {
      alert('Selecione pelo menos um dia da semana de funcionamento.');
      return;
    }
    if (horarioFechamento <= horarioAbertura) {
      alert('O horário de fechamento deve ser posterior ao horário de abertura.');
      return;
    }

    const horarioFormatado = formatarHorarioFuncionamento(
      diasFuncionamento,
      horarioAbertura,
      horarioFechamento
    );

    const executarSalvamento = () => {
      if (editandoUbs) {
        onUpdateUbs(editandoUbs.id, {
          nome,
          endereco,
          bairro,
          telefone,
          horario_funcionamento: horarioFormatado,
          ativa,
        });
      } else {
        onCreateUbs({
          cnes,
          nome,
          endereco,
          bairro,
          cidade,
          uf,
          telefone,
          horario_funcionamento: horarioFormatado,
        });
      }
      setConfirmacao(null);
      setModalAberto(false);
    };

    if (!editandoUbs) {
      setConfirmacao({
        title: 'Confirmar cadastro de UBS',
        message: `Deseja realmente cadastrar a unidade "${nome}" (CNES ${cnes})?`,
        confirmLabel: 'Sim, cadastrar UBS',
        variant: 'primary',
        onConfirm: executarSalvamento,
      });
      return;
    }

    if (ativa !== editandoUbs.ativa) {
      setConfirmacao({
        title: ativa ? 'Confirmar ativação da UBS' : 'Confirmar desativação da UBS',
        message: ativa
          ? `Deseja realmente reativar a unidade "${nome}"?`
          : `Deseja realmente desativar a unidade "${nome}"? Os profissionais e agendas vinculados a ela poderão ser afetados.`,
        confirmLabel: ativa ? 'Sim, ativar UBS' : 'Sim, desativar UBS',
        variant: ativa ? 'success' : 'danger',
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
            Unidades Básicas de Saúde
          </h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Cadastro e gerenciamento das Unidades Básicas de Saúde.
          </p>
        </div>

        <button
          type="button"
          onClick={abrirModalNova}
          className="inline-flex items-center gap-2 bg-[#004489] hover:bg-[#003366] text-white font-semibold text-sm px-5 py-2.5 rounded-lg shadow-xs transition-colors"
        >
          <Plus className="w-4 h-4" />
          <span>Cadastrar Nova UBS</span>
        </button>
      </div>

      {/* Cards de Unidades */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {ubsList.map((u) => (
          <div
            key={u.id}
            className="bg-white rounded-xl border border-slate-200 p-6 shadow-2xs flex flex-col justify-between space-y-4"
          >
            <div>
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="w-11 h-11 rounded-xl bg-[#EEF4FF] text-[#004489] flex items-center justify-center shrink-0">
                    <Building2 className="w-6 h-6" />
                  </div>
                  <div>
                    <h2 className="font-bold text-base text-slate-900">
                      {u.nome}
                    </h2>
                    <p className="text-xs font-mono text-slate-500">
                      CNES: {u.cnes}
                    </p>
                  </div>
                </div>

                {u.ativa ? (
                  <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    Ativa
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-red-100 text-red-800">
                    <XCircle className="w-3.5 h-3.5" />
                    Inativa
                  </span>
                )}
              </div>

              <div className="mt-4 space-y-1.5 text-xs text-slate-600">
                <p className="flex items-center gap-2">
                  <MapPin className="w-4 h-4 text-slate-400" />
                  <span>
                    {u.endereco}, {u.bairro} — {u.cidade}/{u.uf}
                  </span>
                </p>
                <p className="flex items-center gap-2">
                  <Phone className="w-4 h-4 text-slate-400" />
                  <span>
                    {u.telefone || 'Sem telefone'} • {u.horario_funcionamento}
                  </span>
                </p>
              </div>
            </div>

            <div className="pt-4 border-t border-slate-100 flex items-center justify-end gap-2">
              <button
                type="button"
                onClick={() => abrirModalEdicao(u)}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg border border-slate-300 hover:bg-slate-50 text-xs font-semibold text-slate-700"
              >
                <Edit3 className="w-3.5 h-3.5" />
                <span>Atualizar Dados</span>
              </button>
            </div>
          </div>
        ))}
      </div>

      {/* Modal de Cadastro / Edição de UBS */}
      {modalAberto && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="w-full max-w-lg bg-white rounded-xl shadow-xl overflow-hidden border border-slate-200">
            <div className="bg-[#004489] text-white px-6 py-4 flex items-center justify-between">
              <h3 className="font-bold text-base">
                {editandoUbs
                  ? 'Atualizar Dados da UBS'
                  : 'Cadastrar Nova UBS'}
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
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Código CNES
                  </label>
                  <input
                    type="text"
                    required
                    disabled={!!editandoUbs}
                    value={cnes}
                    onChange={(e) => setCnes(e.target.value)}
                    placeholder="2409812"
                    className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-lg disabled:bg-slate-100"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Nome da UBS
                  </label>
                  <input
                    type="text"
                    required
                    value={nome}
                    onChange={(e) => setNome(e.target.value)}
                    placeholder="Ex: UBS Central — Picos"
                    className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-lg"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Endereço
                </label>
                <input
                  type="text"
                  required
                  value={endereco}
                  onChange={(e) => setEndereco(e.target.value)}
                  className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-lg"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Bairro
                  </label>
                  <input
                    type="text"
                    required
                    value={bairro}
                    onChange={(e) => setBairro(e.target.value)}
                    className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-lg"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Telefone
                  </label>
                  <input
                    type="text"
                    value={telefone}
                    onChange={(e) => setTelefone(e.target.value)}
                    placeholder="(89) 3422-0000"
                    className="w-full px-3.5 py-2 text-sm border border-slate-300 rounded-lg"
                  />
                </div>
              </div>

              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-2">
                    Dias de Funcionamento
                  </label>
                  <div className="grid grid-cols-7 gap-1.5">
                    {DIAS_SEMANA.map((dia) => {
                      const selecionado = diasFuncionamento.includes(dia);
                      return (
                        <button
                          key={dia}
                          type="button"
                          onClick={() => toggleDia(dia)}
                          className={`py-2 rounded-lg text-xs font-bold border transition-all ${
                            selecionado
                              ? 'bg-[#004489] text-white border-[#004489] shadow-2xs'
                              : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-100'
                          }`}
                        >
                          {dia}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      Horário de Abertura
                    </label>
                    <input
                      type="time"
                      required
                      value={horarioAbertura}
                      onChange={(e) => setHorarioAbertura(e.target.value)}
                      className="w-full px-3.5 py-2 text-sm bg-white border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#004489]"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      Horário de Fechamento
                    </label>
                    <input
                      type="time"
                      required
                      value={horarioFechamento}
                      onChange={(e) => setHorarioFechamento(e.target.value)}
                      className="w-full px-3.5 py-2 text-sm bg-white border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#004489]"
                    />
                  </div>
                </div>

                {diasFuncionamento.length > 0 && (
                  <p className="text-xs text-slate-500">
                    Resumo:{' '}
                    <span className="font-semibold text-[#004489]">
                      {formatarHorarioFuncionamento(
                        diasFuncionamento,
                        horarioAbertura,
                        horarioFechamento
                      )}
                    </span>
                  </p>
                )}
              </div>

              {editandoUbs && (
                <label className="flex items-center gap-2 text-sm text-slate-700 cursor-pointer pt-1">
                  <input
                    type="checkbox"
                    checked={ativa}
                    onChange={(e) => setAtiva(e.target.checked)}
                    className="w-4 h-4 rounded border-slate-300 text-[#004489]"
                  />
                  <span>Unidade ativa</span>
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
                  Salvar UBS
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
