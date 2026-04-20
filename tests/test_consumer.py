import uuid

from sqlalchemy import select

from app.models.payment import Payment, PaymentStatus
from app.services.consumer import PaymentProcessor


class FakeBroker:
    def __init__(self) -> None:
        self.published: list[dict] = []

    async def publish(self, message: dict, queue: str, exchange) -> None:
        self.published.append(
            {
                "message": message,
                "queue": queue,
                "exchange": exchange.name,
            }
        )


async def test_processor_sends_message_to_dlq_after_max_retries(session_factory):
    async with session_factory() as session:
        payment = Payment(
            amount="10.00",
            currency="USD",
            description="test",
            metadata_json={},
            webhook_url="https://example.com/hook",
            idempotency_key="processor-2",
        )
        session.add(payment)
        await session.commit()
        await session.refresh(payment)
        payment_id = str(payment.id)

    webhook = FlakyWebhookSender(fail_times=3)
    broker = FakeBroker()

    async def fake_sleep(_: int) -> None:
        return None

    processor = PaymentProcessor(
        session_factory,
        webhook,
        broker=broker,
        success_probability=0.9,
        random_provider=lambda: 0.99,
        sleeper=fake_sleep,
    )

    try:
        await processor.process(payment_id)
    except RuntimeError as exc:
        assert "Webhook delivery failed" in str(exc)
    else:
        raise AssertionError("Expected RuntimeError")

    assert webhook.calls == 3
    assert len(broker.published) == 1
    assert broker.published[0]["queue"] == "payments.dlq"
    assert broker.published[0]["exchange"] == "payments"
    assert broker.published[0]["message"]["payload"]["payment_id"] == payment_id
    assert broker.published[0]["message"]["attempts"] == 3


class FlakyWebhookSender:
    def __init__(self, fail_times: int = 0) -> None:
        self.fail_times = fail_times
        self.calls = 0

    async def send(self, url: str, payload: dict) -> None:
        self.calls += 1
        if self.calls <= self.fail_times:
            raise RuntimeError("temporary webhook failure")


async def test_processor_updates_payment_and_retries_webhook(session_factory):
    async with session_factory() as session:
        payment = Payment(
            amount="10.00",
            currency="USD",
            description="test",
            metadata_json={},
            webhook_url="https://example.com/hook",
            idempotency_key="processor-1",
        )
        session.add(payment)
        await session.commit()
        await session.refresh(payment)
        payment_id = str(payment.id)

    webhook = FlakyWebhookSender(fail_times=2)
    sleep_calls: list[int] = []

    async def fake_sleep(seconds: int) -> None:
        sleep_calls.append(seconds)

    processor = PaymentProcessor(
        session_factory,
        webhook,
        success_probability=0.9,
        random_provider=lambda: 0.1,
        processing_time_provider=lambda: 0,
        sleeper=fake_sleep,
    )

    status = await processor.process(payment_id)

    assert status == PaymentStatus.succeeded
    assert webhook.calls == 3
    assert sleep_calls == [0, 1, 2]

    async with session_factory() as session:
        db_payment = (await session.execute(select(Payment).where(Payment.id == uuid.UUID(payment_id)))).scalar_one()
        assert db_payment.status == PaymentStatus.succeeded
        assert db_payment.processed_at is not None


async def test_processor_raises_after_max_retries(session_factory):
    async with session_factory() as session:
        payment = Payment(
            amount="10.00",
            currency="USD",
            description="test",
            metadata_json={},
            webhook_url="https://example.com/hook",
            idempotency_key="processor-2",
        )
        session.add(payment)
        await session.commit()
        await session.refresh(payment)
        payment_id = str(payment.id)

    webhook = FlakyWebhookSender(fail_times=3)

    async def fake_sleep(_: int) -> None:
        return None

    processor = PaymentProcessor(
        session_factory,
        webhook,
        success_probability=0.9,
        random_provider=lambda: 0.99,
        sleeper=fake_sleep,
    )

    try:
        await processor.process(payment_id)
    except RuntimeError as exc:
        assert "Webhook delivery failed" in str(exc)
    else:
        raise AssertionError("Expected RuntimeError")

