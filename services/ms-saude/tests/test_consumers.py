"""Consumer de ubs.atualizada: UBS inativada => profissionais desativados + evento por profissional."""
import uuid

from sqlalchemy import select

from app.consumers import BINDING_KEYS, QUEUE_NAME, desativar_profissionais_da_ubs, tratar_evento
from app.database import AsyncSessionLocal
from app.models.saude import EspecialidadeSaude, ModuloAPS, ProfissionalSaude
from conftest import UBS_A, UBS_B


_registros = iter(range(1, 1_000_000))


async def criar_prof(ubs_id, nome, ativo=True, cpf=None):
    async with AsyncSessionLocal() as s:
        p = ProfissionalSaude(
            ubs_id=ubs_id, nome=nome, cpf=cpf or str(uuid.uuid4().int)[:11],
            registro_conselho=f"CRM-PI {next(_registros)}", modulo=ModuloAPS.ESF,
            especialidade=EspecialidadeSaude.MEDICINA, ativo=ativo,
            cadastrado_por_id=uuid.uuid4(),
        )
        s.add(p)
        await s.commit()
        await s.refresh(p)
        return p.id


async def estado(pid):
    async with AsyncSessionLocal() as s:
        return (await s.execute(select(ProfissionalSaude.ativo).where(ProfissionalSaude.id == pid))).scalar_one()


def test_configuracao_do_consumer():
    assert QUEUE_NAME == "ms-saude.ubs-events"
    assert BINDING_KEYS == ["ubs.atualizada"]


async def test_desativar_profissionais_so_afeta_ativos_da_ubs():
    a1 = await criar_prof(UBS_A, "A1")
    a2 = await criar_prof(UBS_A, "A2")
    a_inativo = await criar_prof(UBS_A, "A3", ativo=False)
    b1 = await criar_prof(UBS_B, "B1")

    afetados = await desativar_profissionais_da_ubs(UBS_A)

    assert set(afetados) == {a1, a2}           # o já inativo não é reportado
    assert not await estado(a1) and not await estado(a2)
    assert not await estado(a_inativo)
    assert await estado(b1) is True            # outra UBS intacta


async def test_ubs_inativada_desativa_e_publica_um_evento_por_profissional(eventos):
    a1 = await criar_prof(UBS_A, "A1")
    a2 = await criar_prof(UBS_A, "A2")

    await tratar_evento("ubs.atualizada", {"ubs_id": str(UBS_A), "ativa": False})

    assert not await estado(a1) and not await estado(a2)
    assert sorted(e[0] for e in eventos) == ["saude.profissional_desativado"] * 2
    assert {e[1]["profissional_id"] for e in eventos} == {str(a1), str(a2)}
    assert all(e[1]["ubs_id"] == str(UBS_A) and e[1]["motivo"] == "UBS inativada" for e in eventos)


async def test_ubs_continua_ativa_nao_faz_nada(eventos):
    a1 = await criar_prof(UBS_A, "A1")
    await tratar_evento("ubs.atualizada", {"ubs_id": str(UBS_A), "ativa": True})
    assert await estado(a1) is True
    assert eventos == []


async def test_evento_sem_campo_ativa_ou_de_outro_tipo_e_ignorado(eventos):
    a1 = await criar_prof(UBS_A, "A1")
    await tratar_evento("ubs.atualizada", {"ubs_id": str(UBS_A)})
    await tratar_evento("ubs.criada", {"ubs_id": str(UBS_A), "ativa": False})
    assert await estado(a1) is True
    assert eventos == []


async def test_ubs_sem_profissionais_nao_publica(eventos):
    await tratar_evento("ubs.atualizada", {"ubs_id": str(UBS_B), "ativa": False})
    assert eventos == []
