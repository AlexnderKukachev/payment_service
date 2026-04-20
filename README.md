# Async Payment Service

Решение тестового задания на FastAPI + SQLAlchemy Async + RabbitMQ/FastStream.

## Что реализовано

- `POST /api/v1/payments` — создание платежа
- `GET /api/v1/payments/{payment_id}` — получение платежа
- статический API key через `X-API-Key`
- идемпотентность через `Idempotency-Key`
- таблицы `payments` и `outbox`
- outbox pattern
- consumer для обработки платежа
- retry webhook с экспоненциальной задержкой `1s -> 2s -> 4s`
- DLQ для RabbitMQ
- тесты на API, outbox и consumer

## Запуск локально

```bash
poetry install
poetry run python -m pytest
poetry run uvicorn app.main:app --reload
```

## Docker

```bash
docker compose up --build
```
Контейнер rabbitmq-init - Инициализирует очереди и exchange в rabbitMQ, он отрабатывает единожды и перезапуска не требует

При первом запуске применить миграции предварительно дождавшись запуска контейнера "api"
```on first start
docker compose exec api alembic upgrade head
```
После выполнения миграций перезапустить outbox-worker и consumer

## Пример запроса

```bash
curl -X POST http://localhost:8000/api/v1/payments \
  -H "Content-Type: application/json" \
  -H "X-API-Key: super-secret-key" \
  -H "Idempotency-Key: order-123" \
  -d '{
    "amount": "100.50",
    "currency": "USD",
    "description": "Order #123",
    "metadata": {"order_id": "123"},
    "webhook_url": "https://example.com/webhook"
  }'
```

## Что стоит доработать перед production

- добавить distributed lock / `SELECT FOR UPDATE` для конкурирующих dispatch-процессов
- добавить observability: logs, metrics, tracing
- добавить более строгую проверку идемпотентности на случай гонок
- вынести креды из docker-compose
