import asyncio
import logging

from faststream.rabbit import RabbitBroker
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.messaging.outbox_publisher import RabbitOutboxPublisher
from app.services.outbox import OutboxDispatcher

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()


class OutboxWorker:
    def __init__(self, poll_interval: float = 1.0) -> None:
        self.poll_interval = poll_interval
        self.broker = RabbitBroker(settings.rabbitmq_url)
        self.publisher = RabbitOutboxPublisher(self.broker)

    async def run(self) -> None:
        await self.broker.connect()
        logger.info("Outbox worker started")

        try:
            while True:
                published_count = await self._dispatch_once()
                if published_count:
                    logger.info("Published %s outbox event(s)", published_count)

                await asyncio.sleep(self.poll_interval)
        finally:
            await self.broker.close()

    async def _dispatch_once(self) -> int:
        async with SessionLocal() as session:  # type: AsyncSession
            dispatcher = OutboxDispatcher(session, self.publisher)
            return await dispatcher.dispatch_pending()


async def main() -> None:
    worker = OutboxWorker(poll_interval=1.0)
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())