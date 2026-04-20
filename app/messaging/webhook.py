import httpx

from app.core.config import get_settings


class HttpxWebhookSender:
    def __init__(self) -> None:
        settings = get_settings()
        self._timeout = settings.webhook_timeout_seconds

    async def send(self, url: str, payload: dict) -> None:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
