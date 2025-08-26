# app/consumers.py
import asyncio
import json
import random

from app import config
from app.rabbitmq import consume_queue, publish_message
from app.storage import notificacoes, set_status


async def handler_entrada(message):
    data = json.loads(message.body)
    trace = data["traceId"]
    print("[ENTRADA]", trace)

    # garante que o trace existe (pode ter reiniciado o servidor)
    notificacoes.setdefault(trace, {
        "mensagemId": data.get("mensagemId"),
        "conteudoMensagem": data.get("conteudoMensagem"),
        "tipoNotificacao": data.get("tipoNotificacao"),
        "status": "RECEBIDO",
        "historico": []
    })

    # 10–15% de falha aleatória (usei 0.15)
    if random.random() < 0.15:
        set_status(trace, "FALHA_PROCESSAMENTO_INICIAL")
        await publish_message(config.QUEUE_RETRY, data)
    else:
        # simula processamento
        await asyncio.sleep(random.uniform(1, 1.5))
        set_status(trace, "PROCESSADO_INTERMEDIARIO")
        await publish_message(config.QUEUE_VALIDACAO, data)


async def handler_retry(message):
    data = json.loads(message.body)
    trace = data["traceId"]
    print("[RETRY]", trace)

    notificacoes.setdefault(trace, {
        "mensagemId": data.get("mensagemId"),
        "conteudoMensagem": data.get("conteudoMensagem"),
        "tipoNotificacao": data.get("tipoNotificacao"),
        "status": "RECEBIDO",
        "historico": []
    })

    # atraso antes de reprocessar
    await asyncio.sleep(3)

    # 20% de falha no reprocessamento
    if random.random() < 0.2:
        set_status(trace, "FALHA_FINAL_REPROCESSAMENTO")
        await publish_message(config.QUEUE_DLQ, data)
    else:
        set_status(trace, "REPROCESSADO_COM_SUCESSO")
        await publish_message(config.QUEUE_VALIDACAO, data)


async def handler_validacao(message):
    data = json.loads(message.body)
    trace = data["traceId"]
    print("[VALIDACAO]", trace)

    notificacoes.setdefault(trace, {
        "mensagemId": data.get("mensagemId"),
        "conteudoMensagem": data.get("conteudoMensagem"),
        "tipoNotificacao": data.get("tipoNotificacao"),
        "status": "RECEBIDO",
        "historico": []
    })

    # simula validação/envio
    await asyncio.sleep(random.uniform(0.5, 1))

    # 5% de falha no envio final
    if random.random() < 0.05:
        set_status(trace, "FALHA_ENVIO_FINAL")
        await publish_message(config.QUEUE_DLQ, data)
    else:
        set_status(trace, "ENVIADO_SUCESSO")


async def handler_dlq(message):
    data = json.loads(message.body)
    trace = data["traceId"]
    print("[DLQ]", trace)

    notificacoes.setdefault(trace, {
        "mensagemId": data.get("mensagemId"),
        "conteudoMensagem": data.get("conteudoMensagem"),
        "tipoNotificacao": data.get("tipoNotificacao"),
        "status": "RECEBIDO",
        "historico": []
    })
    set_status(trace, "ENVIADO_DLQ")


async def start_consumers():
    # agenda as tasks (não bloqueia startup)
    asyncio.create_task(consume_queue(config.QUEUE_ENTRADA,   handler_entrada))
    asyncio.create_task(consume_queue(config.QUEUE_RETRY,     handler_retry))
    asyncio.create_task(consume_queue(config.QUEUE_VALIDACAO, handler_validacao))
    asyncio.create_task(consume_queue(config.QUEUE_DLQ,       handler_dlq))
