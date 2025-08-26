import asyncio
import json
import aio_pika
from app import config

# conexão global reaproveitada
_connection = None


async def get_connection():
    """
    Retorna uma conexão robusta com o RabbitMQ.
    Se estiver fechada ou inexistente, cria uma nova.
    """
    global _connection
    if _connection and not _connection.is_closed:
        return _connection

    _connection = await aio_pika.connect_robust(
        config.RABBITMQ_URL,
        timeout=3,        # falha rápido se não conectar
        heartbeat=30,     # mantém conexão viva
        retry_interval=2, # tenta reconectar sozinho
    )
    return _connection


async def publish_message(queue_name: str, message: dict):
    """
    Publica uma mensagem em uma fila específica.
    """
    try:
        conn = await get_connection()
        channel = await conn.channel()
        await channel.declare_queue(queue_name, durable=True)

        body = json.dumps(message).encode()
        await channel.default_exchange.publish(
            aio_pika.Message(body=body),
            routing_key=queue_name,
        )
        print(f"[PUBLISH] -> {queue_name}: {message.get('traceId')}")
    except Exception as e:
        # se der erro, loga mas não quebra a API
        print(f"[PUBLISH][ERRO] {queue_name}: {e}")


async def consume_queue(queue_name: str, handler):
    """
    Fica ouvindo uma fila e dispara o handler para cada mensagem recebida.
    Sempre tenta reconectar em caso de erro.
    """
    while True:
        try:
            conn = await get_connection()
            channel = await conn.channel()
            queue = await channel.declare_queue(queue_name, durable=True)
            print(f"[CONSUME] ouvindo {queue_name}")

            async with queue.iterator() as it:
                async for message in it:
                    async with message.process():
                        await handler(message)

        except Exception as e:
            print(f"[CONSUME][ERRO] {queue_name}: {e}")
            await asyncio.sleep(2)  # espera um pouco e tenta de novo
