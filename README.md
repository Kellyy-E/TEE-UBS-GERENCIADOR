# Sistema de Gerenciamento de Atendimentos em UBS — PET-Saúde Digital (UFPI)

Monorepo da arquitetura em microsserviços do Sistema de Gerenciamento de Atendimentos em Unidades Básicas de Saúde (UBS).

![Diagrama de Funcionamento dos Microsserviços UBS](docs/fluxo_funcionamento_ubs.svg)

## Escopo Implementado (Fases 1, 2 e 3 do Fluxo de Gênese)

1. **`ms-gestao` (`:8001`) — Microsserviço de Profissionais da Gestão & Autenticação:**
   - Inicializa automaticamente o usuário raiz `ADMIN` (`Fase 1`, `RF34`).
   - Permite a delegação administrativa (`Fase 2`, `RF37`), vinculando `FUNCIONARIO_UBS` a uma UBS existente (`RN01`, `RF39`).
   - Gerencia os privilégios e acessos dos Funcionários da UBS (`RF38`).
   - Emite tokens JWT contendo `role` e `ubs_id` para isolamento lógico (`RNF08`).
2. **`ms-ubs` (`:8002`) — Microsserviço de UBS:**
   - Gerencia o cadastro e atualização das Unidades Básicas de Saúde (`RF35`, `RF36`) e fornece o identificador único (`ubs_id`) exigido pelas demais entidades (`RN01`, `RF39`).
3. **`ms-saude` (`:8003`) — Microsserviço de Profissionais da Saúde:**
   - Gerencia o corpo clínico organizado por módulo da APS (`ESF`: `MEDICINA`, `ENFERMAGEM`, `ODONTOLOGIA`; `EMULTI`: `PSICOLOGIA`, `NUTRICAO`) com vínculo estrito à UBS (`Fase 3`, `Seção 3.1`, `RF44`).
4. **`ms-agenda` (`:8004`) — Microsserviço de Agenda:**
   - Gerencia a abertura, definição do módulo (`ESF` ou `EMULTI`), configuração de períodos/dias/vagas, classificação obrigatória (`LIVRE`, `GESTANTE`, `DOENCA_CRONICA`, `CRIANCA`, `PUERPERA`), reabertura manual de vagas e cancelamento total ou parcial de agendas e turnos (`RF01` a `RF04`, `RF19`, `RF21`, `RN02`, `RN05`, `RN10`, `RNF07`).

---

## Frontend, Proxy do Vite e Autenticação

O frontend React (Vite) roda localmente na porta `5173` (`http://localhost:5173`) e utiliza o **proxy nativo do Vite** (`frontend/vite.config.ts`) para encaminhar as chamadas `/api/v1/...` diretamente aos 4 microsserviços (`:8001` a `:8004`), sem necessidade de Nginx. O acesso ao sistema é restrito aos perfis da gestão (`ADMIN` e `FUNCIONARIO_UBS`) via `POST /api/v1/auth/login`, enviando `Authorization: Bearer <JWT>` nas requisições.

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
2. Copie o `.env.example` para `.env` em cada serviço (`services/ms-*/.env`) e ajuste a senha do PostgreSQL se necessário.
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
1. **RabbitMQ (único container):** `docker compose up -d`
2. **Backend (um terminal por serviço):**
   - `ms-gestao`: `uvicorn app.main:app --port 8001 --reload`
   - `ms-ubs`: `uvicorn app.main:app --port 8002 --reload`
   - `ms-saude`: `uvicorn app.main:app --port 8003 --reload`
   - `ms-agenda`: `uvicorn app.main:app --port 8004 --reload`
3. **Frontend:** `cd frontend && npm run dev`

### Endereços locais
- **Frontend:** `http://localhost:5173`
- **Login inicial:** `admin@ufpi.edu.br` / `admin123` (altere as credenciais em produção).
- **Swagger `ms-gestao`:** `http://localhost:8001/docs`
- **Swagger `ms-ubs`:** `http://localhost:8002/docs`
- **Swagger `ms-saude`:** `http://localhost:8003/docs`
- **Swagger `ms-agenda`:** `http://localhost:8004/docs`
- **Painel RabbitMQ:** `http://localhost:15672` (`guest` / `guest`)

---

## Comunicação entre os microsserviços

**Síncrona (HTTP):**

- `ms-gestao → ms-ubs`: valida se a UBS existe e está ativa ao cadastrar/atualizar um funcionário (`RF37`, `RF39`).
- `ms-saude → ms-ubs`: valida a UBS ao cadastrar um profissional (`RF44`, `RF39`).
- `ms-agenda → ms-saude`: valida o profissional antes de abrir a agenda, pela rota **interna** `GET /internal/v1/profissionais/{id}` (`RF02`, `RF39`).

**Assíncrona (RabbitMQ, exchange topic `ubs.events`):**

- `ms-ubs` publica `ubs.criada` / `ubs.atualizada` → `ms-saude` consome e, se `ativa = false`, desativa os profissionais da UBS.
- `ms-saude` publica `saude.profissional_desativado` (UBS inativada ou profissional desativado) → `ms-agenda` consome e cancela as agendas em andamento do profissional.
- `ms-agenda` publica `agenda.aberta` e `agenda.cancelada` (também no cancelamento automático).

Cada consumer usa uma fila durável própria (`ms-saude.ubs-events`, `ms-agenda.saude-events`) e reconecta sozinho se o RabbitMQ cair.

---

## Testando o Fluxo de Gênese (Seção 8.2)

1. **Fase 1 (Admin e UBS):**
   - Faça login como Admin Raiz em `POST /api/v1/auth/login` (`admin@ufpi.edu.br` / `admin123`).
   - Com o token do Admin, crie uma UBS em `POST /api/v1/ubs` e copie o `id` gerado (`ubs_id`).
2. **Fase 2 (Delegação Administrativa):**
   - Ainda com o token do Admin, cadastre um Funcionário da UBS em `POST /api/v1/gestao/funcionarios` informando o `ubs_id`.
3. **Fase 3 (Estruturação Médica e de Agendas):**
   - Faça login com o e-mail/senha do Funcionário da UBS em `POST /api/v1/auth/login`.
   - Cadastre um Profissional da Saúde em `POST /api/v1/saude/profissionais` (o `ubs_id` é vinculado automaticamente pelo token do funcionário e o `modulo` `ESF` ou `EMULTI` é associado conforme a especialidade).
   - Abra uma Agenda em `POST /api/v1/agendas` informando o `profissional_saude_id`, módulo, período, dias da semana, quantidade de vagas e a classificação obrigatória (`RF03`).
