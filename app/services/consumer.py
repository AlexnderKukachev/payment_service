import asyncio
import random
import uuid
from datetime import datetime

from faststream.rabbit import RabbitBroker, RabbitExchange
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.messaging.contracts import WebhookSender
from app.models.payment import Payment, PaymentStatus


class PaymentProcessor:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        webhook_sender: WebhookSender,
        *,
        broker: RabbitBroker | None = None,
        dlq_queue_name: str = "payments.dlq",
        dlq_exchange_name: str = "payments",
        success_probability: float = 0.9,
        random_provider=None,
        processing_time_provider=None,
        sleeper=asyncio.sleep,
    ) -> None:
        self.session_factory = session_factory
        self.webhook_sender = webhook_sender
        self.broker = broker
        self.dlq_queue_name = dlq_queue_name
        self.dlq_exchange_name = dlq_exchange_name
        self.success_probability = success_probability
        self.random_provider = random_provider or random.random
        self.processing_time_provider = processing_time_provider or (lambda: random.uniform(2, 5))
        self.sleeper = sleeper

    async def process(self, payment_id: str) -> PaymentStatus:
        async with self.session_factory() as session:
            payment_uuid = uuid.UUID(payment_id)
            result = await session.execute(select(Payment).where(Payment.id == payment_uuid))
            payment = result.scalar_one()

            processing_time = self.processing_time_provider()
            await self.sleeper(processing_time)
            payment.status = (
                PaymentStatus.succeeded
                if self.random_provider() < self.success_probability
                else PaymentStatus.failed
            )
            payment.processed_at = datetime.utcnow()
            await session.commit()
            await session.refresh(payment)

        await self._send_webhook_with_retry(
            payment.webhook_url,
            {
                "payment_id": str(payment.id),
                "status": payment.status.value,
                "processed_at": payment.processed_at.isoformat() if payment.processed_at else None,
            },
        )
        return payment.status

    async def _send_webhook_with_retry(self, url: str, payload: dict, max_attempts: int = 3) -> None:
        delay = 1
        last_exc = None

        for attempt in range(1, max_attempts + 1):
            try:
                await self.webhook_sender.send(url, payload)
                return
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempt == max_attempts:
                    await self._publish_to_dlq(
                        {
                            "webhook_url": url,
                            "payload": payload,
                            "attempts": attempt,
                            "error": str(exc),
                        }
                    )
                    break

                await self.sleeper(delay)
                delay *= 2

        raise RuntimeError("Webhook delivery failed after retries") from last_exc

    async def _publish_to_dlq(self, message: dict) -> None:
        if self.broker is None:
            return

        await self.broker.publish(
            message,
            queue=self.dlq_queue_name,
            exchange=RabbitExchange(self.dlq_exchange_name),
        )