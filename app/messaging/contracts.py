from typing import Protocol


class EventPublisher(Protocol):
    async def publish(self, topic: str, message: dict) -> None: ...


class WebhookSender(Protocol):
    async def send(self, url: str, payload: dict) -> None: ...
