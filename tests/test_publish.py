# tests/test_publish.py
import pytest
from unittest.mock import AsyncMock
from app.rabbitmq import publish_message

# === Seu teste original (mantido) ===
@pytest.mark.asyncio
async def test_publish_message(monkeypatch):
    mock_channel = AsyncMock()
    mock_connection = AsyncMock()
    mock_connection.channel.return_value = mock_channel
    monkeypatch.setattr("app.rabbitmq.get_connection", AsyncMock(return_value=mock_connection))

    message = {"mensagem": "teste"}
    await publish_message("minha_fila", message)

    assert mock_channel.default_exchange.publish.called


# === Teste completo do caminho feliz ===
@pytest.mark.asyncio
async def test_publish_message_sucesso(monkeypatch):
    """
    Verifica:
      - abertura de canal,
      - declare_queue(durable=True),
      - publish com routing_key = fila,
      - publish chamado 1x.
    """
    mock_channel = AsyncMock()
    mock_connection = AsyncMock()
    mock_connection.channel.return_value = mock_channel
    monkeypatch.setattr("app.rabbitmq.get_connection", AsyncMock(return_value=mock_connection))

    fila = "fila.notificacao.entrada.erick"
    msg = {"traceId": "teste-trace", "conteudoMensagem": "hello"}

    await publish_message(fila, msg)

    mock_connection.channel.assert_awaited()
    mock_channel.declare_queue.assert_awaited_with(fila, durable=True)
    assert mock_channel.default_exchange.publish.await_count == 1

    # checa routing_key correto
    kwargs = mock_channel.default_exchange.publish.await_args.kwargs
    assert kwargs["routing_key"] == fila


# === Teste de resiliência (não explode em exceção) ===
@pytest.mark.asyncio
async def test_publish_message_nao_explode_em_excecao(monkeypatch):
    """
    Se get_connection falhar, publish_message deve capturar e NÃO propagar.
    """
    async def _boom():
        raise RuntimeError("falha simulada")
    monkeypatch.setattr("app.rabbitmq.get_connection", _boom)

    # não deve levantar exceção
    await publish_message("qualquer-fila", {"foo": "bar"})
