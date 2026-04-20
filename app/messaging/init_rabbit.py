import asyncio
import aio_pika


RABBIT_URL = "amqp://guest:guest@rabbitmq:5672/"


async def main() -> None:
    for _ in range(20):
        try:
            connection = await aio_pika.connect_robust(RABBIT_URL)
            break
        except Exception:
            await asyncio.sleep(2)
    else:
        raise RuntimeError("RabbitMQ is not available")

    async with connection:
        channel = await connection.channel()

        payments_exchange = await channel.declare_exchange(
            "payments",
            aio_pika.ExchangeType.DIRECT,
            durable=True,
        )

        dlq_exchange = await channel.declare_exchange(
            "payments.dlq",
            aio_pika.ExchangeType.DIRECT,
            durable=True,
        )

        await channel.declare_queue("payments.new", durable=True)
        dlq_queue = await channel.declare_queue("payments.dlq", durable=True)

        await dlq_queue.bind(dlq_exchange, routing_key="payments.dlq")

        print("RabbitMQ topology initialized")


if __name__ == "__main__":
    asyncio.run(main())