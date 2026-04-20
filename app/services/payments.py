from sqlalchemy.ext.asyncio import AsyncSession

from app.models.outbox import OutboxEvent
from app.models.payment import Payment
from app.repositories.outbox import OutboxRepository
from app.repositories.payments import PaymentRepository
from app.schemas.payment import PaymentCreate


class PaymentService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.payments = PaymentRepository(session)
        self.outbox = OutboxRepository(session)

    async def create_payment(self, payload: PaymentCreate, idempotency_key: str) -> Payment:
        existing = await self.payments.get_by_idempotency_key(idempotency_key)
        if existing:
            return existing

        payment = Payment(
            amount=payload.amount,
            currency=payload.currency,
            description=payload.description,
            metadata_json=payload.metadata,
            webhook_url=str(payload.webhook_url),
            idempotency_key=idempotency_key,
        )
        await self.payments.add(payment)
        await self.outbox.add(
            OutboxEvent(
                topic="payments.new",
                payload={
                    "payment_id": str(payment.id),
                    "webhook_url": payment.webhook_url,
                },
            )
        )
        await self.session.commit()
        await self.session.refresh(payment)
        return payment

    async def get_payment(self, payment_id: str) -> Payment | None:
        return await self.payments.get_by_id(payment_id)
