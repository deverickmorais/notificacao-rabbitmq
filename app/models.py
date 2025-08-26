from pydantic import BaseModel, Field
from typing import Optional
from uuid import UUID, uuid4

class NotificacaoRequest(BaseModel):
    mensagemId: Optional[UUID] = Field(default_factory=uuid4)
    conteudoMensagem: str
    tipoNotificacao: str

class NotificacaoStatus(BaseModel):
    traceId: UUID
    mensagemId: UUID
    conteudoMensagem: str
    tipoNotificacao: str
    status: str
