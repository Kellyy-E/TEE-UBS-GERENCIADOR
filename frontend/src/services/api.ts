import type { AgendaResponse, ProfissionalGestaoResponse, ProfissionalSaudeResponse, UBSResponse } from '../types/backend';

const API_BASE = import.meta.env.VITE_API_URL ?? '';
const TOKEN_KEY = 'ubs_access_token';
export const authToken = { get: () => localStorage.getItem(TOKEN_KEY), set: (v: string) => localStorage.setItem(TOKEN_KEY, v), clear: () => localStorage.removeItem(TOKEN_KEY) };

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  const token = authToken.get();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const response = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const message = body?.detail ?? `Erro HTTP ${response.status}`;
    if (response.status === 401) authToken.clear();
    throw new Error(typeof message === 'string' ? message : JSON.stringify(message));
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}
const post = <T>(path: string, data: unknown) => request<T>(path, { method: 'POST', body: JSON.stringify(data) });
const patch = <T>(path: string, data: unknown) => request<T>(path, { method: 'PATCH', body: JSON.stringify(data) });

export const api = {
  login: (email: string, senha: string) => post<any>('/api/v1/auth/login', { email, senha }),
  listUbs: () => request<UBSResponse[]>('/api/v1/ubs?apenas_ativas=false'),
  createUbs: (data: unknown) => post<UBSResponse>('/api/v1/ubs', data),
  updateUbs: (id: string, data: unknown) => patch<UBSResponse>(`/api/v1/ubs/${id}`, data),
  listFuncionarios: () => request<ProfissionalGestaoResponse[]>('/api/v1/gestao/funcionarios'),
  createFuncionario: (data: unknown) => post<ProfissionalGestaoResponse>('/api/v1/gestao/funcionarios', data),
  updateFuncionario: (id: string, data: unknown) => patch<ProfissionalGestaoResponse>(`/api/v1/gestao/funcionarios/${id}`, data),
  listProfissionais: () => request<ProfissionalSaudeResponse[]>('/api/v1/saude/profissionais?apenas_ativos=false'),
  createProfissional: (data: unknown) => post<ProfissionalSaudeResponse>('/api/v1/saude/profissionais', data),
  updateProfissional: (id: string, data: unknown) => patch<ProfissionalSaudeResponse>(`/api/v1/saude/profissionais/${id}`, data),
  linkProfissional: (id: string) => post<ProfissionalSaudeResponse>(`/api/v1/saude/profissionais/${id}/vincular`, {}),
  listAgendas: () => request<AgendaResponse[]>('/api/v1/agendas?apenas_abertas=false'),
  createAgenda: (data: unknown) => post<AgendaResponse>('/api/v1/agendas', data),
  openAgenda: (id: string) => patch<AgendaResponse>(`/api/v1/agendas/${id}/abrir`, {}),
  cancelAgenda: (id: string, data: unknown) => post<AgendaResponse>(`/api/v1/agendas/${id}/cancelar`, data),
  reopenSlot: (turnoId: string) => post<any>(`/api/v1/agendas/turnos/${turnoId}/reabrir-vaga`, {}),
};
