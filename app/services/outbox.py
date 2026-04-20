from sqlalchemy.ext.asyncio import AsyncSession

from app.messaging.contracts import EventPublisher
from app.repositories.outbox import OutboxRepository


class OutboxDispatcher:
    def __init__(self, session: AsyncSession, publisher: EventPublisher) -> None:
        self.session = session
        self.publisher = publisher
        self.outbox = OutboxRepository(session)

    async def dispatch_pending(self) -> int:
        events = await self.outbox.list_pending()
        published_count = 0
        for event in events:
            await self.publisher.publish(event.topic, event.payload)
            await self.outbox.mark_published(event)
            published_count += 1
        await self.session.commit()
        return published_count
