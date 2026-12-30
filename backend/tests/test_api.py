from types import SimpleNamespace

from aden import RequestCancelledError
from fastapi.testclient import TestClient
from pydantic_ai import models
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel

from app.agent import agent
from app.config import settings
from app.main import app
from app.metering import current_client_ip, get_ip_token_total, record_metric_event

models.ALLOW_MODEL_REQUESTS = False


def _fake_model_factory(reply_text="Respuesta de prueba", calls=None):
    def fake_model(messages, info):
        if calls is not None:
            calls.append((messages, info))
        return ModelResponse(parts=[TextPart(content=reply_text)])

    return fake_model


def test_health_returns_ok(temp_db):
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_chat_returns_reply_with_function_model(temp_db):
    calls = []
    model = FunctionModel(_fake_model_factory("Hola, somos IGA Importaciones.", calls))
    payload = {
        "message": "¿Qué servicios ofrece IGA Importaciones?",
        "language": "es",
        "history": [
            {"role": "user", "content": "Hola"},
            {"role": "assistant", "content": "¡Hola! ¿En qué puedo ayudarte?"},
        ],
    }

    with agent.override(model=model):
        with TestClient(app, client=("203.0.113.20", 50000)) as client:
            response = client.post("/api/chat", json=payload)

    assert response.status_code == 200
    assert response.json() == {"reply": "Hola, somos IGA Importaciones."}
    assert len(calls) == 1
    # RAG context instructions must reach the model alongside the base prompt.
    instructions = getattr(calls[0][1], "instructions", "") or ""
    assert instructions.strip()


def test_chat_validation_rejects_empty_message_and_invalid_language(temp_db):
    calls = []
    model = FunctionModel(_fake_model_factory(calls=calls))

    with agent.override(model=model):
        with TestClient(app, client=("203.0.113.21", 50000)) as client:
            empty = client.post(
                "/api/chat",
                json={"message": "", "language": "es", "history": []},
            )
            bad_lang = client.post(
                "/api/chat",
                json={"message": "Hola", "language": "fr", "history": []},
            )

    assert empty.status_code == 422
    assert bad_lang.status_code == 422
    assert calls == []
    assert get_ip_token_total("203.0.113.21") == 0


def test_chat_returns_429_when_ip_budget_exceeded(temp_db, monkeypatch):
    monkeypatch.setattr(settings, "max_tokens_per_ip", 100)
    ip = "203.0.113.30"

    token = current_client_ip.set(ip)
    try:
        record_metric_event(SimpleNamespace(total_tokens=120, input_tokens=80, output_tokens=40))
    finally:
        current_client_ip.reset(token)

    calls = []
    model = FunctionModel(_fake_model_factory(calls=calls))

    with agent.override(model=model):
        with TestClient(app, client=(ip, 50000)) as client:
            response = client.post(
                "/api/chat",
                json={"message": "Hola", "language": "es", "history": []},
            )

    assert response.status_code == 429
    body = response.json()
    assert "detail" in body
    assert isinstance(body["detail"], str) and body["detail"]
    assert calls == []
    assert get_ip_token_total(ip) == 120


def test_chat_translates_aden_request_cancelled_error_to_429(temp_db):
    def cancelling_model(messages, info):
        raise RequestCancelledError("budget exceeded", None)

    model = FunctionModel(cancelling_model)
    with agent.override(model=model):
        with TestClient(app, client=("203.0.113.40", 50000)) as client:
            response = client.post(
                "/api/chat",
                json={"message": "Hola", "language": "es", "history": []},
            )

    assert response.status_code == 429
    assert "detail" in response.json()
    assert isinstance(response.json()["detail"], str) and response.json()["detail"]
