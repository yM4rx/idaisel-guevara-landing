from contextlib import asynccontextmanager

from aden import BeforeRequestAction, RequestCancelledError
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from .agent import agent, build_context_block, to_model_messages
from .config import settings
from .db import init_db
from .metering import (
    check_budget_before_request,
    current_client_ip,
    setup_metering,
    teardown_metering,
)
from .rag import seed_knowledge_base
from .schemas import ChatRequest, ChatResponse

BUDGET_EXCEEDED_DETAIL = (
    "Has alcanzado el límite de tokens disponible para tu conexión. "
    "Por favor contacta a IGA Importaciones LLC en idaisel@igaimportaciones.com "
    "o por WhatsApp al +13056902553."
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    seed_knowledge_base()
    await setup_metering()
    try:
        yield
    finally:
        await teardown_metering()


app = FastAPI(title="IGA Importaciones AI Assistant", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def client_ip_middleware(request: Request, call_next) -> Response:
    client_ip = request.client.host if request.client else "unknown"
    token = current_client_ip.set(client_ip)
    try:
        return await call_next(request)
    finally:
        current_client_ip.reset(token)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest) -> ChatResponse:
    budget = check_budget_before_request({}, None)
    if budget.action == BeforeRequestAction.CANCEL:
        raise HTTPException(
            status_code=429,
            detail=budget.reason or BUDGET_EXCEEDED_DETAIL,
        )

    context_block = build_context_block(payload.message, payload.language)
    message_history = to_model_messages(payload.history)
    try:
        result = await agent.run(
            payload.message,
            message_history=message_history,
            instructions=context_block,
        )
    except RequestCancelledError as exc:
        raise HTTPException(status_code=429, detail=BUDGET_EXCEEDED_DETAIL) from exc

    return ChatResponse(reply=result.output)
