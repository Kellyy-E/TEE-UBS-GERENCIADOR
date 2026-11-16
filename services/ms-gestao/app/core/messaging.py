import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict

import aio_pika

logger = logging.getLogger("ms-gestao.messaging")

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/")
EXCHANGE_NAME = "ubs.events"


async def publish_event(routing_key: str, payload: Dict[str, Any]) -> None:
    """Publica um evento de domínio assíncrono da Gestão no RabbitMQ."""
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

