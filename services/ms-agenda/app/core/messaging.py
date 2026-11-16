import asyncio
import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, Iterable

import aio_pika

logger = logging.getLogger("ms-agenda.messaging")

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/")
EXCHANGE_NAME = "ubs.events"

EventHandler = Callable[[str, Dict[str, Any]], Awaitable[None]]


async def publish_event(routing_key: str, payload: Dict[str, Any]) -> None:
    """Publica um evento de domínio assíncrono no RabbitMQ."""
    event_envelope = {
        "event": routing_key,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "data": payload,
    }
    try:
        connection = await aio_pika.connect_robust(RABBITMQ_URL, timeout=3.0)
        async with connection:
            channel = await connection.channel()
            exchange = await channel.declare_exchange(
                EXCHANGE_NAME, aio_pika.ExchangeType.TOPIC, durable=True
            )
            message = aio_pika.Message(
                body=json.dumps(event_envelope, default=str).encode("utf-8"),
                content_type="application/json",
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
            )
            await exchange.publish(message, routing_key=routing_key)
            logger.info("Evento publicado com sucesso: %s", routing_key)
    except Exception as exc:
        logger.warning(
            "Não foi possível publicar evento '%s' no RabbitMQ (%s). Prosseguindo fluxo.",
            routing_key,
            exc,
        )


async def consume_events(
    queue_name: str,
    binding_keys: Iterable[str],
    handler: EventHandler,
    retry_seconds: float = 5.0,
) -> None:
    """Consome eventos da exchange topic 'ubs.events' em uma fila durável própria do serviço."""
    keys = list(binding_keys)
    while True:
        try:
            connection = await aio_pika.connect_robust(RABBITMQ_URL, timeout=5.0)
            async with connection:
                channel = await connection.channel()
                await channel.set_qos(prefetch_count=10)
                exchange = await channel.declare_exchange(
                    EXCHANGE_NAME, aio_pika.ExchangeType.TOPIC, durable=True
                )
                queue = await channel.declare_queue(queue_name, durable=True)
                for key in keys:
                    await queue.bind(exchange, routing_key=key)
                logger.info("Consumindo %s da fila '%s'", keys, queue_name)

                async with queue.iterator() as messages:
                    async for message in messages:
                        async with message.process(requeue=False):
                            try:
                                envelope = json.loads(message.body)
                                await handler(envelope["event"], envelope["data"])
                            except Exception:
                                logger.exception(
                                    "Falha ao tratar evento na fila '%s'", queue_name
                                )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning(
                "Consumer da fila '%s' sem conexão com o RabbitMQ (%s). Nova tentativa em %.0fs.",
                queue_name,
                exc,
                retry_seconds,
            )
            await asyncio.sleep(retry_seconds)

