"""Loop de consumo do RabbitMQ (aio-pika simulado)."""
import asyncio
import json
from unittest.mock import AsyncMock, MagicMock

import aio_pika
import pytest

from app.core import messaging


class _Msg:
    def __init__(self, body):
        self.body = body

    def process(self, requeue=False):
        m = MagicMock()
        m.__aenter__ = AsyncMock(return_value=None)
        m.__aexit__ = AsyncMock(return_value=False)
        return m


class _Iter:
    def __init__(self, msgs):
        self._msgs = list(msgs)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    def __aiter__(self):
        return self

    async def __anext__(self):
        if not self._msgs:
            raise asyncio.CancelledError  # encerra o loop infinito do consumer
        return self._msgs.pop(0)


def _conexao(msgs):
    queue = MagicMock()
    queue.bind = AsyncMock()
    queue.iterator = MagicMock(return_value=_Iter(msgs))
    channel = MagicMock()
    channel.set_qos = AsyncMock()
    channel.declare_exchange = AsyncMock(return_value=MagicMock())
    channel.declare_queue = AsyncMock(return_value=queue)
    conn = MagicMock()
    conn.channel = AsyncMock(return_value=channel)
    conn.__aenter__ = AsyncMock(return_value=conn)
    conn.__aexit__ = AsyncMock(return_value=False)
    return conn, channel, queue


async def test_consume_declara_fila_duravel_faz_bind_e_entrega_ao_handler(monkeypatch):
    envelope = {"event": "x.y", "data": {"a": 1}}
    conn, channel, queue = _conexao([_Msg(json.dumps(envelope).encode())])
    monkeypatch.setattr(aio_pika, "connect_robust", AsyncMock(return_value=conn))
    handler = AsyncMock()

    with pytest.raises(asyncio.CancelledError):
        await messaging.consume_events("fila-teste", ["x.y", "x.z"], handler)

    channel.declare_queue.assert_awaited_once_with("fila-teste", durable=True)
    assert [c.kwargs["routing_key"] for c in queue.bind.await_args_list] == ["x.y", "x.z"]
    handler.assert_awaited_once_with("x.y", {"a": 1})


async def test_erro_no_handler_ou_mensagem_invalida_nao_derruba_o_consumer(monkeypatch):
    msgs = [_Msg(b"nao-e-json"), _Msg(json.dumps({"event": "a", "data": {}}).encode())]
    conn, *_ = _conexao(msgs)
    monkeypatch.setattr(aio_pika, "connect_robust", AsyncMock(return_value=conn))
    handler = AsyncMock(side_effect=RuntimeError("falha no handler"))

    with pytest.raises(asyncio.CancelledError):
        await messaging.consume_events("fila", ["a"], handler)

    handler.assert_awaited_once()  # a 2ª mensagem foi processada apesar do erro da 1ª


async def test_reconecta_apos_falha_de_conexao(monkeypatch):
    conn, *_ = _conexao([])
    connect = AsyncMock(side_effect=[ConnectionError("broker fora"), conn])
    monkeypatch.setattr(aio_pika, "connect_robust", connect)
    sleep = AsyncMock()
    monkeypatch.setattr(messaging.asyncio, "sleep", sleep)

    with pytest.raises(asyncio.CancelledError):
        await messaging.consume_events("fila", ["a"], AsyncMock(), retry_seconds=7)

    assert connect.await_count == 2
    sleep.assert_awaited_once_with(7)
