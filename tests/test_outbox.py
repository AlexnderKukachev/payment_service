from sqlalchemy.ext.asyncio import AsyncSession

from app.models.outbox import OutboxEvent
from app.services.outbox import OutboxDispatcher


class FakePublisher:
    def __init__(self) -> None:
        self.messages: list[tuple[str, dict]] = []

    async def publish(self, topic: str, message: dict) -> None:
        self.messages.append((topic, message))


async def test_dispatch_pending_publishes_events(session_factory):
    async with session_factory() as session:  # type: AsyncSession
        session.add(OutboxEvent(topic="payments.new", payload={"payment_id": "1"}))
        await session.commit()

    publisher = FakePublisher()

    async with session_factory() as session:
        dispatcher = OutboxDispatcher(session, publisher)
        published_count = await dispatcher.dispatch_pending()

    assert published_count == 1
    assert publisher.messages == [("payments.new", {"payment_id": "1"})]
