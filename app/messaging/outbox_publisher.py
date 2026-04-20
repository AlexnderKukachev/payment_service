from faststream.rabbit import RabbitBroker, RabbitExchange

from app.core.config import get_settings
from app.messaging.faststream_app import payments_exchange

settings = get_settings()


class RabbitOutboxPublisher:
    def __init__(self, broker: RabbitBroker) -> None:
        self.broker = broker

    async def publish(self, topic: str, message: dict) -> None:
        exchange = RabbitExchange("payments")
        await self.broker.publish(
            message,
            queue=topic,
            exchange=exchange,
        )