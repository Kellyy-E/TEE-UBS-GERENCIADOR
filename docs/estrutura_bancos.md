# Estrutura dos Bancos de Dados (*Database per Service*)

Este documento descreve a modelagem relacional dos **4 bancos de dados PostgreSQL isolados** que compõem a fase inicial do sistema (Fases 1, 2 e 3).

![Diagrama Entidade-Relacionamento dos 4 Bancos](diagrama_bancos_er.svg)

---

## Diagrama ER (Mermaid)

```mermaid
erDiagram
    %% BANCO 1: db_ubs
    UNIDADES_SAUDE {
        UUID id PK "Identificador único da UBS (Fase 1 / RF35)"
        VARCHAR(20) cnes UK "Código Nacional (Único)"
        VARCHAR(150) nome
        VARCHAR(255) endereco
        VARCHAR(100) bairro
        VARCHAR(100) cidade
        VARCHAR(2) uf
        VARCHAR(30) telefone
        VARCHAR(120) horario_funcionamento
        BOOLEAN ativa "Se false, dispara evento no RabbitMQ"
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }

    %% BANCO 2: db_gestao
    PROFISSIONAIS_GESTAO {
        UUID id PK
        VARCHAR(150) nome
        VARCHAR(150) email UK "Usado no Login"
        VARCHAR(14) cpf UK
        VARCHAR(255) senha_hash "Bcrypt"
        ENUM role "ADMIN | FUNCIONARIO_UBS (RF38)"
        UUID ubs_id "Ref Lógica -> UNIDADES_SAUDE.id (Nulo só p/ ADMIN)"
        BOOLEAN ativo "Gerenciamento de acesso (RF38)"
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }

    %% BANCO 3: db_saude
    PROFISSIONAIS_SAUDE {
        UUID id PK
        UUID ubs_id "Ref Lógica -> UNIDADES_SAUDE.id (RN01/RNF08)"
        VARCHAR(150) nome
        VARCHAR(150) email UK "Login na página web (RF44/RF45)"
        VARCHAR(14) cpf UK
        VARCHAR(255) senha_hash "Bcrypt"
        VARCHAR(40) registro_conselho "CRM, COREN, CRO, CRP, CRN"
        ENUM modulo "ESF | EMULTI (Seção 3.1)"
        ENUM especialidade "MEDICINA | ENFERMAGEM | ODONTOLOGIA | PSICOLOGIA | NUTRICAO"
        BOOLEAN ativo
        UUID cadastrado_por_id "Ref Lógica -> PROFISSIONAIS_GESTAO.id (RNF07)"
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }

    %% BANCO 4: db_agenda
    AGENDAS {
        UUID id PK
        UUID ubs_id "Ref Lógica -> UNIDADES_SAUDE.id"
        UUID profissional_saude_id "Ref Lógica -> PROFISSIONAIS_SAUDE.id"
        ENUM modulo "ESF | EMULTI (RN02 / RF02)"
        ENUM especialidade "Copiado do profissional na abertura"
        ENUM classificacao "LIVRE | GESTANTE | DOENCA_CRONICA | CRIANCA | PUERPERA (RF03)"
        ENUM status "RASCUNHO | AGENDA_ABERTA | CANCELADA_PARCIALMENTE | CANCELADA_TOTALMENTE | ENCERRADA"
        DATE data_inicio
        DATE data_fim
        ARRAY_VARCHAR dias_atendimento "Ex: [SEG, QUA, SEX]"
        TIME horario_inicio
        TIME horario_fim
        INTEGER duracao_agenda_minutos
        ENUM recorrencia "UNICA | SEMANAL | QUINZENAL | MENSAL"
        INTEGER quantidade_vagas
        UUID criado_por_funcionario_id "Auditoria RNF07"
        UUID cancelado_por_funcionario_id "Auditoria RNF07 (Nulo se automático)"
        VARCHAR(255) motivo_cancelamento "RN10 / RF04"
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }

    TURNOS_ATENDIMENTO {
        UUID id PK
        UUID agenda_id FK "FK Física -> AGENDAS.id (ON DELETE CASCADE)"
        DATE data_turno "Data específica gerada (ex: 2026-11-02)"
        TIME horario_inicio
        TIME horario_fim
        INTEGER vagas_totais
        INTEGER vagas_disponiveis "Controla ocupação e reabertura de vagas (RN05/RF19)"
        ENUM status "ATIVO | CANCELADO"
        VARCHAR(255) motivo_cancelamento
    }

    %% Relacionamento Físico (Mesmo Banco: db_agenda)
    AGENDAS ||--o{ TURNOS_ATENDIMENTO : "possui (1:N físico)"

    %% Relacionamentos Lógicos entre Microsserviços (UUID)
    UNIDADES_SAUDE ||..o{ PROFISSIONAIS_GESTAO : "ubs_id (RN01)"
    UNIDADES_SAUDE ||..o{ PROFISSIONAIS_SAUDE : "ubs_id (RN01)"
    UNIDADES_SAUDE ||..o{ AGENDAS : "ubs_id (RN01)"
    PROFISSIONAIS_SAUDE ||..o{ AGENDAS : "profissional_saude_id"
```
