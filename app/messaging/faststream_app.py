from faststream import FastStream
from faststream.rabbit import RabbitBroker, RabbitExchange, RabbitQueue

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.messaging.webhook import HttpxWebhookSender
from app.services.consumer import PaymentProcessor

settings = get_settings()
broker = RabbitBroker(settings.rabbitmq_url)
app = FastStream(broker)

payments_exchange = RabbitExchange("payments", durable=True)
new_queue = RabbitQueue("payments.new", durable=True)
dlq_exchange = RabbitExchange("payments.dlq", durable=True)
dlq_queue = RabbitQueue("payments.dlq", durable=True)

processor = PaymentProcessor(
    SessionLocal,
    HttpxWebhookSender(),
    broker=broker,
    dlq_queue_name=dlq_queue.name,
    dlq_exchange_name=dlq_exchange.name)


@broker.subscriber(new_queue, exchange=payments_exchange)
async def handle_payment(message: dict) -> None:
    await processor.process(message["payment_id"])
