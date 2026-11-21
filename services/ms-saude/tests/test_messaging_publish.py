"""Testes do publicador de eventos (aio-pika simulado, sem RabbitMQ)."""
import json
from unittest.mock import AsyncMock, MagicMock

import aio_pika

from app.core import messaging


def _conexao_falsa(exchange):
    channel = MagicMock()
    channel.declare_exchange = AsyncMock(return_value=exchange)
    connection = MagicMock()
    connection.channel = AsyncMock(return_value=channel)
    connection.__aenter__ = AsyncMock(return_value=connection)
    connection.__aexit__ = AsyncMock(return_value=False)
    return connection, channel


async def test_publish_event_monta_envelope_e_publica_na_exchange_topic(monkeypatch):
    exchange = MagicMock()
    exchange.publish = AsyncMock()
    connection, channel = _conexao_falsa(exchange)
    monkeypatch.setattr(aio_pika, "connect_robust", AsyncMock(return_value=connection))

    await messaging.publish_event("saude.profissional_cadastrado", {"ubs_id": "123"})

    channel.declare_exchange.assert_awaited_once_with(
        "ubs.events", aio_pika.ExchangeType.TOPIC, durable=True
    )
    exchange.publish.assert_awaited_once()
    mensagem = exchange.publish.await_args.args[0]
    assert exchange.publish.await_args.kwargs["routing_key"] == "saude.profissional_cadastrado"
    assert mensagem.content_type == "application/json"
    assert mensagem.delivery_mode == aio_pika.DeliveryMode.PERSISTENT
    envelope = json.loads(mensagem.body)
    assert envelope["event"] == "saude.profissional_cadastrado"
    assert envelope["data"] == {"ubs_id": "123"}
    assert "timestamp" in envelope


async def test_publish_event_nao_propaga_falha_do_rabbitmq(monkeypatch):
    monkeypatch.setattr(
        aio_pika, "connect_robust", AsyncMock(side_effect=ConnectionError("broker fora do ar"))
    )
    # não deve levantar exceção: o fluxo principal segue mesmo sem broker
    await messaging.publish_event("saude.profissional_cadastrado", {"ubs_id": "123"})
