# Armazenamento em memória
# notificacoes[traceId] = {
#   "mensagemId": str,
#   "conteudoMensagem": str,
#   "tipoNotificacao": str,
#   "status": str,              # status atual
#   "historico": [              # lista de eventos (status + timestamp)
#       {"status": str, "ts": str}
#   ]
# }
from datetime import datetime

notificacoes = {}

def set_status(trace_id: str, status: str):
    n = notificacoes.get(trace_id)
    if not n:
        return
    n["status"] = status
    n.setdefault("historico", []).append({
        "status": status,
        "ts": datetime.utcnow().isoformat() + "Z"
    })
