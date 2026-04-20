from sqlalchemy import func, select

from app.models.outbox import OutboxEvent
from app.models.payment import Payment


def payment_payload() -> dict:
    return {
        "amount": "100.50",
        "currency": "USD",
        "description": "Test payment",
        "metadata": {"order_id": "123"},
        "webhook_url": "https://example.com/webhook",
    }


async def test_create_payment_returns_202(client):
    response = await client.post(
        "/api/v1/payments",
        headers={"X-API-Key": "test-api-key", "Idempotency-Key": "abc-123"},
        json=payment_payload(),
    )

    assert response.status_code == 202
    data = response.json()
    assert data["status"] == "pending"
    assert data["payment_id"]


async def test_create_payment_is_idempotent(client, session_factory):
    headers = {"X-API-Key": "test-api-key", "Idempotency-Key": "same-key"}
    first = await client.post("/api/v1/payments", headers=headers, json=payment_payload())
    second = await client.post("/api/v1/payments", headers=headers, json=payment_payload())

    assert first.status_code == 202
    assert second.status_code == 202
    assert first.json()["payment_id"] == second.json()["payment_id"]

    async with session_factory() as session:
        payments_count = await session.scalar(select(func.count()).select_from(Payment))
        outbox_count = await session.scalar(select(func.count()).select_from(OutboxEvent))

    assert payments_count == 1
    assert outbox_count == 1


async def test_get_payment_returns_details(client):
    create_response = await client.post(
        "/api/v1/payments",
        headers={"X-API-Key": "test-api-key", "Idempotency-Key": "get-me"},
        json=payment_payload(),
    )
    payment_id = create_response.json()["payment_id"]

    get_response = await client.get(
        f"/api/v1/payments/{payment_id}",
        headers={"X-API-Key": "test-api-key"},
    )

    assert get_response.status_code == 200
    assert get_response.json()["id"] == payment_id
    assert get_response.json()["metadata"] == {"order_id": "123"}


async def test_invalid_api_key_returns_401(client):
    response = await client.post(
        "/api/v1/payments",
        headers={"X-API-Key": "wrong", "Idempotency-Key": "abc-123"},
        json=payment_payload(),
    )

    assert response.status_code == 401
