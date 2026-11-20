import os
from datetime import date, timedelta
from typing import Dict, List, Optional
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.messaging import publish_event
from app.core.security import CurrentUser, RoleGestao, require_funcionario_ubs
from app.database import get_db
from app.models.agenda import (
    MAPA_MODULO_POR_ESPECIALIDADE,
    Agenda,
    ClassificacaoAgenda,
    EspecialidadeSaude,
    ModuloAPS,
    StatusAgenda,
    StatusTurno,
    TurnoAtendimento,
)
from app.schemas.agenda import (
    AgendaCreate,
    AgendaResponse,
    CancelamentoAgendaRequest,
    ReaberturaVagaResponse,
)

MS_SAUDE_URL = os.getenv("MS_SAUDE_URL", "http://localhost:8003")

MAPA_WEEKDAY = {
    0: "SEG",
    1: "TER",
    2: "QUA",
    3: "QUI",
    4: "SEX",
    5: "SAB",
    6: "DOM",
}

router = APIRouter(prefix="/api/v1/agendas", tags=["Gestão de Agendas e Módulos (UBS)"])


async def validar_profissional_saude_na_ubs(
    profissional_id: UUID, ubs_id: UUID
) -> Dict:
    """
    Fase 3 (Fluxo de Gênese / RF39): As Agendas exigem logicamente a existência prévia
    de uma UBS e de um Profissional da Saúde vinculado a ela.
    """
    async with httpx.AsyncClient(timeout=5.0) as client:
        try:
            resp = await client.get(
                f"{MS_SAUDE_URL}/internal/v1/profissionais/{profissional_id}"
            )
        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Falha ao comunicar com o Microsserviço de Profissionais da Saúde: {exc}",
            ) from exc

        if resp.status_code == status.HTTP_404_NOT_FOUND:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Profissional da saúde '{profissional_id}' não encontrado no ms-saude.",
            )
        resp.raise_for_status()
        prof_data = resp.json()

        if str(prof_data.get("ubs_id")) != str(ubs_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Violação RN01/RNF08: O profissional da saúde informado pertence a outra UBS.",
            )
        if not prof_data.get("ativo", False):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="O profissional da saúde selecionado está inativo.",
            )
        return prof_data


def gerar_turnos_periodo(payload: AgendaCreate) -> List[TurnoAtendimento]:
    """Gera os turnos de atendimento para os dias da semana selecionados dentro do período."""
    turnos: List[TurnoAtendimento] = []
    cursor: date = payload.data_inicio
    dias_set = set(payload.dias_atendimento)

    while cursor <= payload.data_fim:
        dia_sigla = MAPA_WEEKDAY[cursor.weekday()]
        if dia_sigla in dias_set:
            turnos.append(
                TurnoAtendimento(
                    data_turno=cursor,
                    horario_inicio=payload.horario_inicio,
                    horario_fim=payload.horario_fim,
                    vagas_totais=payload.quantidade_vagas,
                    vagas_disponiveis=payload.quantidade_vagas,
                    status=StatusTurno.ATIVO,
                )
            )
        cursor += timedelta(days=1)
    return turnos


@router.post("", response_model=AgendaResponse, status_code=status.HTTP_201_CREATED)
async def criar_e_configurar_agenda(
    payload: AgendaCreate,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_funcionario_ubs),
):
    """
    Implementa RF01, RF02, RF03, RF39 e RN02:
    Configura e abre uma agenda vinculada à UBS do funcionário, definindo o módulo (ESF ou eMulti),
    validando o profissional de saúde e sua especialidade, e exigindo classificação
    (Livre, Gestante, Doença Crônica, Criança ou Puérpera).
    """
    target_ubs_id = (
        current_user.ubs_id
        if current_user.role == RoleGestao.FUNCIONARIO_UBS
        else payload.ubs_id
    )
    if not target_ubs_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O identificador da UBS (ubs_id) é obrigatório (RN01 / RF39).",
        )

    prof_data = await validar_profissional_saude_na_ubs(
        payload.profissional_saude_id, target_ubs_id
    )
    especialidade_prof = EspecialidadeSaude(prof_data["especialidade"])
    modulo_esperado = MAPA_MODULO_POR_ESPECIALIDADE[especialidade_prof]

    if payload.modulo is not None and payload.modulo != modulo_esperado:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Incompatibilidade de módulo (Seção 3.1 / RN02): O profissional possui especialidade '{especialidade_prof.value}', que pertence ao módulo '{modulo_esperado.value}'.",
        )

    turnos_gerados = gerar_turnos_periodo(payload)
    if not turnos_gerados:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nenhum turno foi gerado para os dias da semana informados dentro do período [data_inicio, data_fim].",
        )

    status_inicial = (
        StatusAgenda.AGENDA_ABERTA
        if payload.abrir_imediatamente
        else StatusAgenda.RASCUNHO
    )

    nova_agenda = Agenda(
        ubs_id=target_ubs_id,
        profissional_saude_id=payload.profissional_saude_id,
        modulo=modulo_esperado,
        especialidade=especialidade_prof,
        classificacao=payload.classificacao,
        status=status_inicial,
        data_inicio=payload.data_inicio,
        data_fim=payload.data_fim,
        dias_atendimento=payload.dias_atendimento,
        horario_inicio=payload.horario_inicio,
        horario_fim=payload.horario_fim,
        duracao_agenda_minutos=payload.duracao_agenda_minutos,
        recorrencia=payload.recorrencia,
        quantidade_vagas=payload.quantidade_vagas,
        criado_por_funcionario_id=current_user.user_id,
        turnos=turnos_gerados,
    )

    db.add(nova_agenda)
    await db.commit()
    await db.refresh(nova_agenda)

    await publish_event(
        "agenda.aberta",
        {
            "agenda_id": str(nova_agenda.id),
            "ubs_id": str(nova_agenda.ubs_id),
            "profissional_saude_id": str(nova_agenda.profissional_saude_id),
            "modulo": nova_agenda.modulo.value,
            "especialidade": nova_agenda.especialidade.value,
            "classificacao": nova_agenda.classificacao.value,
            "status": nova_agenda.status.value,
            "total_turnos": len(nova_agenda.turnos),
            "criado_por": str(current_user.user_id),
        },
    )
    return nova_agenda


@router.patch("/{agenda_id}/abrir", response_model=AgendaResponse)
async def abrir_agenda(
    agenda_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_funcionario_ubs),
):
    """
    RF01: O sistema deve permitir que o funcionário da UBS abra uma agenda,
    alterando seu status para 'AGENDA_ABERTA'.
    """
    result = await db.execute(select(Agenda).where(Agenda.id == agenda_id))
    agenda = result.scalar_one_or_none()
    if not agenda:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Agenda não encontrada."
        )

    if (
        current_user.role == RoleGestao.FUNCIONARIO_UBS
        and agenda.ubs_id != current_user.ubs_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Violação de isolamento (RNF08): Esta agenda pertence a outra UBS.",
        )

    if agenda.status != StatusAgenda.RASCUNHO:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Somente agendas em RASCUNHO podem ser abertas.",
        )
    if not any(turno.status == StatusTurno.ATIVO for turno in agenda.turnos):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Não é possível abrir uma agenda sem turnos ativos.",
        )
    agenda.status = StatusAgenda.AGENDA_ABERTA
    await db.commit()
    await db.refresh(agenda)
    return agenda


@router.post("/{agenda_id}/cancelar", response_model=AgendaResponse)
async def cancelar_agenda(
    agenda_id: UUID,
    payload: CancelamentoAgendaRequest,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_funcionario_ubs),
):
    """
    RF04 / RN10 / RF21 / RNF07: Permite que o funcionário cancele total ou parcialmente
    uma agenda já criada, exigindo justificativa, liberando/atualizando os horários e registrando auditoria.
    """
    result = await db.execute(select(Agenda).where(Agenda.id == agenda_id))
    agenda = result.scalar_one_or_none()
    if not agenda:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Agenda não encontrada."
        )

    if (
        current_user.role == RoleGestao.FUNCIONARIO_UBS
        and agenda.ubs_id != current_user.ubs_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Violação de isolamento (RNF08): Esta agenda pertence a outra UBS.",
        )

    if agenda.status in (StatusAgenda.CANCELADA_TOTALMENTE, StatusAgenda.ENCERRADA):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Não é possível cancelar uma agenda totalmente cancelada ou encerrada.",
        )

    if agenda.status not in (StatusAgenda.AGENDA_ABERTA, StatusAgenda.CANCELADA_PARCIALMENTE):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Somente agendas abertas ou parcialmente canceladas podem receber novo cancelamento.",
        )

    turnos_afetados: List[str] = []

    if payload.cancelamento_total:
        agenda.status = StatusAgenda.CANCELADA_TOTALMENTE
        agenda.motivo_cancelamento = payload.motivo
        agenda.cancelado_por_funcionario_id = current_user.user_id
        for turno in agenda.turnos:
            turno.status = StatusTurno.CANCELADO
            turno.vagas_disponiveis = 0
            turno.motivo_cancelamento = payload.motivo
            turnos_afetados.append(str(turno.id))
    else:
        ids_para_cancelar = set(payload.turnos_ids or [])
        ids_validos = {turno.id for turno in agenda.turnos if turno.status == StatusTurno.ATIVO}
        if not ids_para_cancelar or not ids_para_cancelar.issubset(ids_validos):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Informe somente turnos ativos pertencentes a esta agenda.",
            )
        for turno in agenda.turnos:
            if turno.id in ids_para_cancelar:
                turno.status = StatusTurno.CANCELADO
                turno.vagas_disponiveis = 0
                turno.motivo_cancelamento = payload.motivo
                turnos_afetados.append(str(turno.id))

        if not turnos_afetados:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Nenhum dos turnos informados pertence a esta agenda.",
            )
        restantes_ativos = [t for t in agenda.turnos if t.status == StatusTurno.ATIVO]
        agenda.status = (
            StatusAgenda.CANCELADA_TOTALMENTE
            if not restantes_ativos
            else StatusAgenda.CANCELADA_PARCIALMENTE
        )
        agenda.motivo_cancelamento = payload.motivo
        agenda.cancelado_por_funcionario_id = current_user.user_id

    await db.commit()
    await db.refresh(agenda)

    await publish_event(
        "agenda.cancelada",
        {
            "agenda_id": str(agenda.id),
            "ubs_id": str(agenda.ubs_id),
            "cancelamento_total": payload.cancelamento_total,
            "turnos_cancelados_ids": turnos_afetados,
            "motivo": payload.motivo,
            "cancelado_por_funcionario_id": str(current_user.user_id),
        },
    )

    resp = AgendaResponse.model_validate(agenda)
    resp.orientacao_pec = (
        "ATENÇÃO (RF21 / RN10): Cancele também no sistema oficial do governo (PEC) "
        "todas as consultas agendadas nos turnos afetados por este cancelamento."
    )
    return resp


@router.post("/turnos/{turno_id}/reabrir-vaga", response_model=ReaberturaVagaResponse)
async def reabrir_vaga_manualmente(
    turno_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(require_funcionario_ubs),
):
    """
    RN05 / RF19 / RF20: Permite que o funcionário da UBS reabra manualmente a vaga e o horário
    de uma consulta cancelada pelo paciente, orientando-o a cancelar também no PEC.
    """
    result = await db.execute(
        select(TurnoAtendimento).where(TurnoAtendimento.id == turno_id)
    )
    turno = result.scalar_one_or_none()
    if not turno:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Turno de atendimento não encontrado."
        )

    res_agenda = await db.execute(select(Agenda).where(Agenda.id == turno.agenda_id))
    agenda = res_agenda.scalar_one()

    if (
        current_user.role == RoleGestao.FUNCIONARIO_UBS
        and agenda.ubs_id != current_user.ubs_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Violação de isolamento (RNF08): Este turno pertence a outra UBS.",
        )

    if turno.status != StatusTurno.ATIVO:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Não é possível reabrir vaga em um turno cancelado.",
        )
    if turno.vagas_disponiveis >= turno.vagas_totais:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Todas as vagas deste turno já estão disponíveis.",
        )

    turno.vagas_disponiveis += 1
    await db.commit()
    await db.refresh(turno)

    return ReaberturaVagaResponse(
        turno_id=turno.id,
        agenda_id=turno.agenda_id,
        data_turno=turno.data_turno,
        horario_inicio=turno.horario_inicio,
        horario_fim=turno.horario_fim,
        vagas_totais=turno.vagas_totais,
        vagas_disponiveis=turno.vagas_disponiveis,
        orientacao_pec=(
            "ATENÇÃO (RF20 / RN09): Certifique-se de cancelar também no PEC a consulta "
            "anteriormente agendada para esta vaga."
        ),
    )


@router.get("", response_model=List[AgendaResponse])
async def listar_agendas(
    ubs_id: Optional[UUID] = None,
    modulo: Optional[ModuloAPS] = None,
    especialidade: Optional[EspecialidadeSaude] = None,
    classificacao: Optional[ClassificacaoAgenda] = None,
    apenas_abertas: bool = True,
    db: AsyncSession = Depends(get_db),
):
    """
    Lista agendas e seus respectivos turnos ativos.
    Atende tanto à visão administrativa (RNF02) quanto à consulta de módulos/turnos com
    disponibilidade ativa (RF06).
    """
    stmt = select(Agenda)
    if ubs_id:
        stmt = stmt.where(Agenda.ubs_id == ubs_id)
    if modulo:
        stmt = stmt.where(Agenda.modulo == modulo)
    if especialidade:
        stmt = stmt.where(Agenda.especialidade == especialidade)
    if classificacao:
        stmt = stmt.where(Agenda.classificacao == classificacao)
    if apenas_abertas:
        stmt = stmt.where(
            Agenda.status.in_(
                [StatusAgenda.AGENDA_ABERTA, StatusAgenda.CANCELADA_PARCIALMENTE]
            )
        )

    result = await db.execute(stmt.order_by(Agenda.data_inicio))
    return list(result.scalars().all())
