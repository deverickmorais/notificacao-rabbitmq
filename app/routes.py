# app/routes.py
from fastapi import APIRouter, HTTPException, BackgroundTasks
from uuid import uuid4

from app.models import NotificacaoRequest
from app import config
from app.rabbitmq import publish_message
from app.storage import notificacoes, set_status  # requer storage.py com set_status

router = APIRouter()


@router.post("/api/notificar", status_code=202)
async def notificar(req: NotificacaoRequest, background_tasks: BackgroundTasks):
    """
    Recebe a solicitação de notificação, cria um traceId, persiste estado inicial,
    e publica em background na fila de entrada.
    """
    trace_id = str(uuid4())

    # monta o payload que seguirá pelo pipeline
    data = {
        "traceId": trace_id,
        "mensagemId": str(req.mensagemId),
        "conteudoMensagem": req.conteudoMensagem,
        "tipoNotificacao": req.tipoNotificacao,
    }

    # persiste estado inicial em memória (com histórico)
    notificacoes[trace_id] = {
        "mensagemId": str(req.mensagemId),
        "conteudoMensagem": req.conteudoMensagem,
        "tipoNotificacao": req.tipoNotificacao,
        "status": "RECEBIDO",
        "historico": [],  # será preenchido pelo set_status
    }
    # registra no histórico + atualiza status atual
    set_status(trace_id, "RECEBIDO")

    # publica em background para não bloquear a resposta HTTP
    background_tasks.add_task(publish_message, config.QUEUE_ENTRADA, data)

    # 202 Accepted + ids para rastreio
    return {"traceId": trace_id, "mensagemId": req.mensagemId}


@router.get("/api/notificacao/status/{traceId}")
def consultar_status(traceId: str):
    """
    Retorna o estado atual + histórico da notificação.
    404 se o traceId não existir em memória.
    """
    # log opcional para depuração
    # print(f"[STATUS] consultando {traceId} | chaves={list(notificacoes.keys())}")

    data = notificacoes.get(traceId)
    if not data:
        raise HTTPException(status_code=404, detail="TraceId não encontrado")
    return data
