# Sistema de Notificações Assíncronas (FastAPI + RabbitMQ)

Backend em **FastAPI** com pipeline assíncrono usando **RabbitMQ** (entrada → retry → validação → sucesso/DLQ), com **status em memória** e **histórico** por `traceId`. Inclui **teste unitário** com mocks do `aio-pika`.

## Sumário
- [Requisitos](#requisitos)
- [Instalação](#instalação)
- [Configuração do RabbitMQ](#configuração-do-rabbitmq)
- [Executando a API](#executando-a-api)
- [Endpoints](#endpoints)
- [Exemplos de uso](#exemplos-de-uso)
- [Testes](#testes)
- [Estrutura do Projeto](#estrutura-do-projeto)
- [Como o pipeline funciona](#como-o-pipeline-funciona)
- [Troubleshooting](#troubleshooting)
- [Critérios atendidos](#critérios-atendidos)

---

## Requisitos
- Python 3.11+ (testado com 3.12)
- RabbitMQ (CloudAMQP **ou** local via Docker)

## Instalação
```bash
pip install -r requirements.txt
```

> Se precisar: `pip install fastapi uvicorn pydantic aio-pika pytest pytest-asyncio`

## Configuração do RabbitMQ
Edite `app/config.py`.

### Opção 1 — CloudAMQP (recomendado)
Use **TLS + vhost**:
```python
RABBITMQ_URL = "amqps://bjnuffmq:gj-YQIiEXyfxQxjsZtiYDKeXIT8ppUq7@jaragua-01.lmq.cloudamqp.com/bjnuffmq"
QUEUE_ENTRADA   = "fila.notificacao.entrada.erick"
QUEUE_RETRY     = "fila.notificacao.retry.erick"
QUEUE_VALIDACAO = "fila.notificacao.validacao.erick"
QUEUE_DLQ       = "fila.notificacao.dlq.erick"
```

### Opção 2 — Local com Docker
```bash
docker run -d --name rabbitmq -p 5672:5672 -p 15672:15672 rabbitmq:3-management
```
E no `config.py`:
```python
RABBITMQ_URL = "amqp://guest:guest@localhost:5672/"
```

---

## Executando a API
```bash
python run.py
```

Logs esperados ao subir:
```
[STARTUP] agendando consumidores...
[CONSUME] ouvindo fila.notificacao.entrada.erick
[CONSUME] ouvindo fila.notificacao.retry.erick
[CONSUME] ouvindo fila.notificacao.validacao.erick
[CONSUME] ouvindo fila.notificacao.dlq.erick
Uvicorn running on http://127.0.0.1:8000
```

**Docs interativas (Swagger):**
- http://127.0.0.1:8000/docs

**Health check:**
- GET `http://127.0.0.1:8000/` → `{"ok": true}`

---

## Endpoints

### POST `/api/notificar`  (202 Accepted)
**Body (JSON):**
```json
{
  "conteudoMensagem": "Olá, teste",
  "tipoNotificacao": "EMAIL"
}
```
- `mensagemId` (UUID) é opcional; gerado se não enviado.
- `tipoNotificacao`: `EMAIL` | `SMS` | `PUSH`.

**Resposta (202):**
```json
{ "traceId": "<uuid>", "mensagemId": "<uuid>" }
```

### GET `/api/notificacao/status/{traceId}`
**Resposta (200):**
```json
{
  "mensagemId": "<uuid>",
  "conteudoMensagem": "Olá, teste",
  "tipoNotificacao": "EMAIL",
  "status": "ENVIADO_SUCESSO",
  "historico": [
    {"status":"RECEBIDO","ts":"2025-08-26T18:34:34Z"},
    {"status":"PROCESSADO_INTERMEDIARIO","ts":"..."},
    {"status":"ENVIADO_SUCESSO","ts":"..."}
  ]
}
```
**404** se `traceId` desconhecido.

---

## Exemplos de uso

### PowerShell (Windows)

**Criar notificação**
```powershell
$body = @{ conteudoMensagem = "Ola"; tipoNotificacao = "EMAIL" } | ConvertTo-Json -Depth 3
$r = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/notificar" -Method POST `
  -Body ([System.Text.Encoding]::UTF8.GetBytes($body)) `
  -ContentType "application/json; charset=utf-8"
$r
```

**Consultar status**
```powershell
Invoke-RestMethod -Uri ("http://127.0.0.1:8000/api/notificacao/status/" + $r.traceId) -Method GET
```

**Polling do status (10x, 1s)**
```powershell
1..10 | % {
  (Invoke-RestMethod -Uri ("http://127.0.0.1:8000/api/notificacao/status/" + $r.traceId)).status
  Start-Sleep 1
}
```

### cURL
```bash
curl -X POST http://127.0.0.1:8000/api/notificar   -H 'Content-Type: application/json'   -d '{"conteudoMensagem":"Ola","tipoNotificacao":"EMAIL"}'
```
```bash
curl http://127.0.0.1:8000/api/notificacao/status/<TRACE_ID>
```

> **Modo de demonstração (opcional):** você pode ter flags no payload (`force_fail_initial`, `force_fail_retry`, `force_fail_final`) para forçar caminhos sem editar o código. Ex.:  
> `{"conteudoMensagem":"Teste","tipoNotificacao":"EMAIL","force_fail_initial":true}`  
> Se não quiser essas flags na entrega final, mantenha a versão probabilística.

---

## Testes
Testes unitários do **publish** com mocks de `aio-pika`.

Rodar:
```bash
python -m pytest -q
```

Saída esperada:
```
...                                                                 [100%]
3 passed in 0.4s
```

---

## Estrutura do Projeto
```
.
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI app + startup dos consumidores
│   ├── routes.py            # Endpoints /api/notificar e /api/notificacao/status/{traceId}
│   ├── models.py            # Pydantic (validação)
│   ├── consumers.py         # 4 consumidores (entrada, retry, validação, DLQ)
│   ├── rabbitmq.py          # conexão robusta (aio-pika), publish/consume
│   ├── storage.py           # memória: estados + histórico + set_status
│   └── config.py            # RABBITMQ_URL + nomes das filas
├── tests/
│   └── test_publish.py      # testes unitários (publish com mocks)
├── requirements.txt
└── run.py                   # uvicorn app.main:app
```

---

## Como o pipeline funciona
1. **POST** recebe a notificação, cria `traceId`, salva em memória com status **RECEBIDO** e publica em `fila.notificacao.entrada.<nome>`.
2. **Consumidor Entrada**
   - chance **10–15%**: falha → status **FALHA_PROCESSAMENTO_INICIAL** → envia para **retry**
   - senão: simula processamento → **PROCESSADO_INTERMEDIARIO** → envia para **validação**
3. **Consumidor Retry**
   - espera 3s; chance **~20%**: falha → **FALHA_FINAL_REPROCESSAMENTO** → **DLQ**
   - senão: **REPROCESSADO_COM_SUCESSO** → envia para **validação**
4. **Consumidor Validação/Envio**
   - simula envio; chance **~5%**: **FALHA_ENVIO_FINAL** → **DLQ**
   - senão: **ENVIADO_SUCESSO**
5. **Consumidor DLQ**
   - marca **ENVIADO_DLQ** e loga.

---

## Troubleshooting

- **Fica parado em “Application startup complete” e sem “[CONSUME] ouvindo …”**  
  Verifique `RABBITMQ_URL`:
  - CloudAMQP precisa **amqps://** e **vhost** no final!  
    Ex.: `amqps://user:pass@host/vhost`
  - Teste local com Docker se a rede bloquear CloudAMQP.

- **POST retorna 202, mas status não muda de “RECEBIDO”**  
  - Veja se aparecem logs `[PUBLISH]` e `[ENTRADA]`.  
  - Se só `[PUBLISH]`, consumidores podem não estar conectados (URL/Firewall).  
  - Confirme que o servidor foi iniciado com os consumidores (evento `startup` no `main.py`).

- **Pytest não encontra testes**  
  - Arquivo deve se chamar `tests/test_publish.py`.  
  - Rode `python -m pytest -q` na **raiz** do projeto.

---

## Critérios atendidos
- ✅ **Backend** FastAPI com validação Pydantic.  
- ✅ **Publicação RabbitMQ** com conexão **robusta** e **reutilizada** (aio-pika).  
- ✅ **Pipeline completo** com 4 consumidores (entrada → retry → validação → sucesso/DLQ).  
- ✅ **Falhas aleatórias**: 10–15% (entrada), 20% (retry), 5% (final).  
- ✅ **Status em memória** com **histórico** (timestamps).  
- ✅ **API**: `POST /api/notificar` (202 + `traceId`, `mensagemId`) e `GET /api/notificacao/status/{traceId}`.  
- ✅ **Teste unitário** do publish com mocks do RabbitMQ (`pytest`).  
- ✅ **Boas práticas**: organização por módulos, logs, timeouts e reconexão.
