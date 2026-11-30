# Sistema de Gerenciamento de Atendimentos em UBS — PET-Saúde Digital (UFPI)

Monorepo da arquitetura em microsserviços do Sistema de Gerenciamento de Atendimentos em Unidades Básicas de Saúde (UBS): 4 microsserviços FastAPI (cada um com seu próprio banco PostgreSQL), mensageria via RabbitMQ e um frontend React (Vite).

![Diagrama de Funcionamento dos Microsserviços UBS](docs/fluxo_funcionamento_ubs.svg)

## Sumário

- [Escopo implementado](#escopo-implementado-fases-1-2-e-3-do-fluxo-de-gênese)
- [Estrutura do repositório](#estrutura-do-repositório)
- [Frontend, proxy do Vite e autenticação](#frontend-proxy-do-vite-e-autenticação)
- [Como executar localmente](#como-executar-localmente-postgresql-local--rabbitmq-em-container)
- [Endpoints](#endpoints)
- [Comunicação entre os microsserviços](#comunicação-entre-os-microsserviços)
- [Testes automáticos](#testes-automáticos)
- [Testando o Fluxo de Gênese](#testando-o-fluxo-de-gênese-seção-82)

---

## Escopo Implementado (Fases 1, 2 e 3 do Fluxo de Gênese)

1. **`ms-gestao` (`:8001`) — Profissionais da Gestão & Autenticação:**
   - Inicializa automaticamente o usuário raiz `ADMIN` (`Fase 1`, `RF34`), com as credenciais de `ADMIN_INITIAL_EMAIL` / `ADMIN_INITIAL_PASSWORD`.
   - Permite a delegação administrativa (`Fase 2`, `RF37`), vinculando `FUNCIONARIO_UBS` a uma UBS existente e ativa (`RN01`, `RF39`).
   - Gerencia os privilégios e acessos dos Funcionários da UBS (`RF38`), incluindo a revogação de acesso (`ativo = false`) e a troca de senha. E-mail e CPF são únicos (HTTP `409` em caso de duplicidade, inclusive ao atualizar o e-mail).
   - Emite tokens JWT contendo `role` e `ubs_id` para isolamento lógico (`RNF08`).
2. **`ms-ubs` (`:8002`) — Unidades Básicas de Saúde:**
   - Gerencia o cadastro e a atualização das UBS (`RF35`, `RF36`) e fornece o identificador único (`ubs_id`) exigido pelas demais entidades (`RN01`, `RF39`). O `cnes` é único e não pode ser alterado.
   - A listagem e a consulta são públicas; criar e atualizar exigem `ADMIN`. Inativar uma UBS publica `ubs.atualizada` no RabbitMQ.
3. **`ms-saude` (`:8003`) — Profissionais da Saúde (corpo clínico):**
   - Organiza o corpo clínico por módulo da APS (`ESF`: `MEDICINA`, `ENFERMAGEM`, `ODONTOLOGIA`; `EMULTI`: `PSICOLOGIA`, `NUTRICAO`). O `modulo` é inferido da `especialidade` (`Seção 3.1`, `RF44`).
   - O cadastro é um **cadastro geral de profissionais**: `cpf` e `registro_conselho` (CRM, COREN, CRO, CRP, CRN) são únicos em todo o sistema.
   - `FUNCIONARIO_UBS` cadastra já vinculado à própria UBS. `ADMIN` pode informar uma `ubs_id` ou cadastrar o profissional **sem UBS**, para ser vinculado depois.
   - O endpoint `POST /api/v1/saude/profissionais/{id}/vincular` vincula um profissional sem UBS à UBS do funcionário (ou à `ubs_id` informada pelo `ADMIN`). Se o profissional já pertence a outra UBS, retorna `409` (bloqueado).
   - A listagem é visível para a gestão e aceita os filtros `ubs_id`, `apenas_sem_ubs`, `modulo`, `especialidade` e `apenas_ativos`. A edição por `FUNCIONARIO_UBS` é restrita a profissionais da própria UBS.
4. **`ms-agenda` (`:8004`) — Agendas e Turnos:**
   - Gerencia a abertura, o módulo (`ESF` ou `EMULTI`, derivado da especialidade do profissional), o período, os dias da semana, os horários, a quantidade de vagas e a classificação obrigatória (`LIVRE`, `GESTANTE`, `DOENCA_CRONICA`, `CRIANCA`, `PUERPERA`).
   - A agenda tem a **duração** (`duracao`: `UNICA`, `SEMANAL`, `QUINZENAL` ou `MENSAL`, padrão `SEMANAL`) e a **duração do atendimento em minutos** (`duracao_agenda_minutos`, de 5 a 240, padrão 30).
   - Gera os turnos a partir do período e dos dias selecionados, permite a reabertura manual de vagas e o cancelamento total ou parcial de agendas e turnos (`RF01` a `RF04`, `RF19`, `RF21`, `RN02`, `RN05`, `RN10`, `RNF07`). Cancelamentos devolvem a orientação de cancelar também no PEC (`RF21`).

A modelagem dos 4 bancos está em [`docs/estrutura_bancos.md`](docs/estrutura_bancos.md).

---

## Estrutura do repositório

```
.
├── docker-compose.yml        # bancos PostgreSQL, RabbitMQ, 4 microsserviços, API Gateway e Frontend
├── .dockerignore             # ignora __pycache__, .venv, .env, node_modules e dist no build Docker
├── .env.example              # variáveis compartilhadas (Docker / AWS / local)
├── start-dev.ps1             # modo local: sobe RabbitMQ + 4 microsserviços + frontend Vite
├── run-tests.ps1 / .sh       # roda os testes dos 4 microsserviços
├── docs/                     # diagramas e modelagem dos bancos
├── gateway/                  # API Gateway Nginx (roteamento /api/v1/*)
├── frontend/                 # React 18 + Vite + Tailwind (+ Dockerfile e nginx.conf)
│   └── src/
│       ├── pages/            # Login, Dashboard, Agendas, Profissionais, Funcionarios, Ubs
│       ├── components/       # Layout, ConfirmModal
│       ├── services/api.ts   # cliente HTTP (JWT no header Authorization)
│       └── types/backend.ts  # tipos espelhando os schemas dos microsserviços
└── services/
    ├── requirements-test.txt # dependências de teste
    ├── ms-gestao/            # :8001 (+ Dockerfile)
    ├── ms-ubs/               # :8002 (+ Dockerfile)
    ├── ms-saude/             # :8003 (+ Dockerfile)
    └── ms-agenda/            # :8004 (+ Dockerfile)
        ├── app/              # main, api/v1/router, models, schemas, core (security, messaging), consumers
        ├── tests/            # testes pytest do serviço
        └── .env.example
```

---

## Frontend, Proxy do Vite e Autenticação

O frontend React (Vite) roda localmente na porta `5173` (`http://localhost:5173`) e utiliza o **proxy nativo do Vite** (`frontend/vite.config.ts`) para encaminhar as chamadas `/api/v1/...` diretamente aos 4 microsserviços (`:8001` a `:8004`), sem necessidade de Nginx. O acesso é restrito aos perfis da gestão (`ADMIN` e `FUNCIONARIO_UBS`) via `POST /api/v1/auth/login`; o token é enviado como `Authorization: Bearer <JWT>` e guardado no `localStorage`.

Telas disponíveis:

| Tela | O que faz |
|---|---|
| **Login** | Autenticação da gestão. |
| **Dashboard** | Visão geral da UBS selecionada: agendas ativas, corpo clínico e atalhos. |
| **Agendas** | Lista e filtra por especialidade/módulo, cria agendas, abre rascunhos, cancela total/parcialmente (com justificativa) e reabre vagas de um turno. |
| **Pessoas › Profissionais da Saúde** | Cadastro, edição, ativação/desativação e vínculo à UBS, com filtro por situação do vínculo (minha UBS, sem UBS, outra UBS). |
| **Pessoas › Profissionais da Gestão** | Cadastro e gerenciamento de acesso dos funcionários (criar e editar exigem `ADMIN` no backend). |
| **Unidades (UBS)** | Cadastro e edição das UBS, com dias e horário de funcionamento (criar e editar exigem `ADMIN` no backend). |

As confirmações de ações nas telas de Agendas, Profissionais, Funcionários e UBS usam o componente `ConfirmModal`. O `ADMIN` escolhe a UBS ativa no menu lateral; o `FUNCIONARIO_UBS` fica fixo na própria UBS.

## Como Executar com Docker (AWS / Produção ou Local)

1. Copie `.env.example` para `.env` na raiz e ajuste as senhas/segredos para produção:
   ```bash
   cp .env.example .env
   ```
   *(Na AWS EC2, use `FRONTEND_PORT=80` para servir o portal direto na porta HTTP padrão; em ambiente local, se a porta 80 estiver ocupada, defina `FRONTEND_PORT=3000` no `.env`.)*
2. Suba todos os 11 containers (4 bancos PostgreSQL isolados, RabbitMQ, 4 microsserviços FastAPI, API Gateway Nginx e Frontend Nginx):
   ```bash
   docker compose up -d --build
   ```
   - **Frontend (ATENDE UBS):** `http://localhost` (ou `http://IP_PUBLICO_EC2` na AWS)
   - **API Gateway:** `http://localhost:8080`
   - **Login inicial:** `admin@ufpi.edu.br` / `admin123` (**altere no `.env` em produção**)
   - **Painel RabbitMQ:** `http://localhost:15672` *(mantenha fechado no Security Group da AWS)*

## Como Executar Localmente (PostgreSQL local + RabbitMQ em container)

### Pré-requisitos
- **PostgreSQL** local rodando na porta `5432` com os 4 bancos criados (`db_gestao`, `db_ubs`, `db_saude`, `db_agenda`).
- **Python 3.11+** e **Node.js 18+**.
- **Docker** apenas para o broker **RabbitMQ**.

### Configuração inicial (primeira vez)
1. Crie o ambiente virtual Python e instale as dependências dos serviços:
```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r services/ms-gestao/requirements.txt -r services/ms-ubs/requirements.txt -r services/ms-saude/requirements.txt -r services/ms-agenda/requirements.txt
```
2. Copie o `.env.example` para `.env` em cada serviço (`services/ms-*/.env`) e ajuste a senha do PostgreSQL se necessário. As tabelas são criadas automaticamente na primeira inicialização de cada serviço.
3. Instale as dependências do frontend:
```powershell
cd frontend
npm install
```

### Subindo o sistema
Execute o script auxiliar na raiz do projeto (sobe o container do RabbitMQ, os 4 microsserviços FastAPI e o frontend Vite):

```powershell
.\start-dev.ps1
```

Ou suba manualmente:
1. **RabbitMQ (único container):** `docker compose up -d rabbitmq`
2. **Backend (um terminal por serviço, dentro de `services/ms-*` e com o `.venv` ativo):**
   - `ms-gestao`: `uvicorn app.main:app --port 8001 --reload`
   - `ms-ubs`: `uvicorn app.main:app --port 8002 --reload`
   - `ms-saude`: `uvicorn app.main:app --port 8003 --reload`
   - `ms-agenda`: `uvicorn app.main:app --port 8004 --reload`
3. **Frontend:** `cd frontend && npm run dev`

Se o PowerShell bloquear o script (`não está assinado digitalmente`), libere a execução apenas na sessão atual com `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.

### Endereços locais
- **Frontend:** `http://localhost:5173`
- **Login inicial:** `admin@ufpi.edu.br` / `admin123` (valores padrão do `.env.example`; **altere as credenciais em produção**).
- **Swagger `ms-gestao`:** `http://localhost:8001/docs`
- **Swagger `ms-ubs`:** `http://localhost:8002/docs`
- **Swagger `ms-saude`:** `http://localhost:8003/docs`
- **Swagger `ms-agenda`:** `http://localhost:8004/docs`
- **Painel RabbitMQ:** `http://localhost:15672` (`guest` / `guest`)
- **Health check:** `GET /health` em cada serviço.

### Variáveis de ambiente principais
| Variável | Uso |
|---|---|
| `DATABASE_URL` | Conexão assíncrona com o PostgreSQL do serviço (`postgresql+asyncpg://...`). |
| `RABBITMQ_URL` | Broker de mensagens. |
| `JWT_SECRET_KEY`, `JWT_ALGORITHM` | **Devem ser iguais nos 4 serviços**, pois todos validam o mesmo token. |
| `JWT_EXPIRE_MINUTES` | Validade do token (`ms-gestao`). |
| `ADMIN_INITIAL_EMAIL`, `ADMIN_INITIAL_PASSWORD` | Usuário raiz criado pelo `ms-gestao` (Fase 1). |
| `MS_UBS_URL`, `MS_SAUDE_URL` | URLs dos serviços chamados por HTTP (`ms-gestao`/`ms-saude` → `ms-ubs`; `ms-agenda` → `ms-saude`). |

---

## Endpoints

Todos os endpoints exigem `Authorization: Bearer <JWT>`, exceto os marcados como públicos.

| Serviço | Método e rota | Perfil | Descrição |
|---|---|---|---|
| `ms-gestao` | `POST /api/v1/auth/login` | público | Login; devolve o JWT, `role` e `ubs_id`. |
| | `POST /api/v1/gestao/funcionarios` | `ADMIN` | Cadastra funcionário vinculado a uma UBS ativa. |
| | `GET /api/v1/gestao/funcionarios` | gestão | Lista (`FUNCIONARIO_UBS` vê só a própria UBS). |
| | `GET /api/v1/gestao/funcionarios/{id}` | gestão | Detalhe (isolado por UBS). |
| | `PATCH /api/v1/gestao/funcionarios/{id}` | `ADMIN` | Atualiza dados, senha, UBS, perfil e acesso. |
| `ms-ubs` | `GET /api/v1/ubs`, `GET /api/v1/ubs/{id}` | público | Lista (`apenas_ativas`) e detalhe. |
| | `POST /api/v1/ubs` | `ADMIN` | Cadastra UBS (`cnes` único). |
| | `PATCH /api/v1/ubs/{id}` | `ADMIN` | Atualiza UBS; `ativa = false` dispara `ubs.atualizada`. |
| `ms-saude` | `POST /api/v1/saude/profissionais` | gestão | Cadastra profissional (CPF e registro únicos). |
| | `GET /api/v1/saude/profissionais` | gestão | Lista com filtros. |
| | `GET /api/v1/saude/profissionais/{id}` | gestão | Detalhe. |
| | `POST /api/v1/saude/profissionais/{id}/vincular` | gestão | Vincula profissional sem UBS à UBS. |
| | `PATCH /api/v1/saude/profissionais/{id}` | gestão | Atualiza; desativar publica `saude.profissional_desativado`. |
| | `GET /internal/v1/profissionais/{id}` | interno | Consumido pelo `ms-agenda` (sem token). |
| `ms-agenda` | `POST /api/v1/agendas` | gestão | Cria a agenda e gera os turnos. |
| | `GET /api/v1/agendas` | público | Lista com filtros (`ubs_id`, `modulo`, `especialidade`, `classificacao`, `apenas_abertas`). |
| | `PATCH /api/v1/agendas/{id}/abrir` | gestão | Abre uma agenda em `RASCUNHO`. |
| | `POST /api/v1/agendas/{id}/cancelar` | gestão | Cancelamento total ou parcial, com motivo. |
| | `POST /api/v1/agendas/turnos/{id}/reabrir-vaga` | gestão | Reabre uma vaga do turno. |

---

## Comunicação entre os microsserviços

**Síncrona (HTTP):**

- `ms-gestao → ms-ubs`: valida se a UBS existe e está ativa ao cadastrar/atualizar um funcionário (`RF37`, `RF39`).
- `ms-saude → ms-ubs`: valida a UBS ao cadastrar ou vincular um profissional (`RF44`, `RF39`).
- `ms-agenda → ms-saude`: valida o profissional antes de abrir a agenda, pela rota **interna** `GET /internal/v1/profissionais/{id}` (`RF02`, `RF39`).

Se o serviço consultado estiver fora do ar, o chamador responde `503`.

**Assíncrona (RabbitMQ, exchange topic `ubs.events`):**

| Evento | Publicado por | Consumido por / efeito |
|---|---|---|
| `ubs.criada` | `ms-ubs` | — |
| `ubs.atualizada` | `ms-ubs` | `ms-saude`: se `ativa = false`, desativa os profissionais da UBS. |
| `saude.profissional_cadastrado` | `ms-saude` | — |
| `saude.profissional_desativado` | `ms-saude` (UBS inativada ou profissional desativado) | `ms-agenda`: cancela as agendas em andamento do profissional. |
| `agenda.aberta`, `agenda.cancelada` | `ms-agenda` (inclusive no cancelamento automático) | — |
| `gestao.funcionario_criado`, `gestao.funcionario_atualizado` | `ms-gestao` | — |

Cada consumer usa uma fila durável própria (`ms-saude.ubs-events`, `ms-agenda.saude-events`) e reconecta sozinho se o RabbitMQ cair. A publicação nunca derruba a requisição: se o broker estiver indisponível, o erro é apenas registrado em log.

---

## Testes Automáticos

Os testes do backend usam **pytest** e **não precisam de PostgreSQL nem de RabbitMQ**: o banco é um SQLite temporário, os eventos publicados são capturados em memória e as chamadas HTTP entre serviços são simuladas com `respx`. Cada serviço tem seu `pytest.ini` e sua pasta `tests/`.

```powershell
# dependências de teste (uma vez, com o .venv ativo)
.\.venv\Scripts\pip install -r services/requirements-test.txt

# roda os 4 microsserviços (um processo pytest por serviço, pois todos têm um pacote "app")
.\run-tests.ps1                 # todos
.\run-tests.ps1 ms-agenda       # apenas um
.\run-tests.ps1 -Cobertura      # com cobertura
```

No Linux/macOS: `./run-tests.sh` (use `PYTHON=.venv/bin/python` para apontar o interpretador e `COV=1` para a cobertura).

O que é coberto: autenticação/JWT e perfis (`ADMIN` x `FUNCIONARIO_UBS`), isolamento por UBS (`RNF08`), vínculo à UBS (`RN01`/`RF39`), seed do admin raiz, mapeamento especialidade → módulo (`Seção 3.1`), geração de turnos, cancelamento total/parcial, reabertura de vaga, publicação de eventos e os consumers do RabbitMQ.

---

## Testando o Fluxo de Gênese (Seção 8.2)

Pelo frontend (`http://localhost:5173`) ou pelo Swagger de cada serviço:

1. **Fase 1 (Admin e UBS):**
   - Faça login como Admin Raiz em `POST /api/v1/auth/login` (`admin@ufpi.edu.br` / `admin123`).
   - Com o token do Admin, crie uma UBS em `POST /api/v1/ubs` e copie o `id` gerado (`ubs_id`).
2. **Fase 2 (Delegação Administrativa):**
   - Ainda com o token do Admin, cadastre um Funcionário da UBS em `POST /api/v1/gestao/funcionarios` informando o `ubs_id`.
3. **Fase 3 (Estruturação Médica e de Agendas):**
   - Faça login com o e-mail/senha do Funcionário da UBS em `POST /api/v1/auth/login`.
   - Cadastre um Profissional da Saúde em `POST /api/v1/saude/profissionais` (o `ubs_id` é vinculado automaticamente pelo token do funcionário e o `modulo` `ESF` ou `EMULTI` é associado conforme a especialidade). Um profissional já cadastrado sem UBS (criado pelo Admin) é vinculado em `POST /api/v1/saude/profissionais/{id}/vincular`.
   - Abra uma Agenda em `POST /api/v1/agendas` informando o `profissional_saude_id`, período, dias da semana, horários, quantidade de vagas, a `duracao` e a classificação obrigatória (`RF03`). O módulo é derivado da especialidade do profissional.
   - Cancele total ou parcialmente em `POST /api/v1/agendas/{id}/cancelar` (o motivo é obrigatório, `RN10`) e siga a orientação de cancelar também no PEC (`RF21`).
