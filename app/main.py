from fastapi import FastAPI
from app.routes import router
from app.consumers import start_consumers
import asyncio

app = FastAPI(title="Sistema de Notificações Assíncronas")
app.include_router(router)

@app.on_event("startup")
async def startup():
    print("[STARTUP] agendando consumidores...")
    try:
        task = asyncio.create_task(start_consumers())
        app.state.consumers_task = task  # opcional: guardar a task
    except Exception as e:
        print("[STARTUP][ERRO]", e)

@app.get("/")
async def health():
    return {"ok": True}
