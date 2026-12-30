from contextvars import ContextVar
from typing import Any

from aden import BeforeRequestResult, MeterOptions, instrument_async, uninstrument_async
from sqlalchemy import func, select

from . import db
from .config import settings
from .db import TokenUsage

current_client_ip: ContextVar[str | None] = ContextVar("current_client_ip", default=None)


def _int_field(event: Any, name: str, default: int | None = None) -> int | None:
    value = event.get(name, default) if isinstance(event, dict) else getattr(event, name, default)
    return None if value is None else int(value)


def record_metric_event(event: Any) -> None:
    """Persist an Aden MetricEvent's token usage attributed to the current client IP."""
    input_tokens = _int_field(event, "input_tokens", 0) or 0
    output_tokens = _int_field(event, "output_tokens", 0) or 0
    total_tokens = _int_field(event, "total_tokens")
    if total_tokens is None:
        total_tokens = input_tokens + output_tokens

    with db.SessionLocal() as session:
        session.add(
            TokenUsage(
                client_ip=current_client_ip.get(),
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                total_tokens=total_tokens,
            )
        )
        session.commit()


def get_ip_token_total(ip: str | None) -> int:
    with db.SessionLocal() as session:
        total = session.scalar(
            select(func.coalesce(func.sum(TokenUsage.total_tokens), 0)).where(
                TokenUsage.client_ip == ip
            )
        )
        return int(total or 0)


def check_budget_before_request(params: dict[str, Any], context: Any) -> BeforeRequestResult:
    """Cancel an LLM request when the current IP has exhausted its cumulative token budget."""
    ip = current_client_ip.get()
    limit = settings.max_tokens_per_ip
    used = get_ip_token_total(ip)
    if used >= limit:
        return BeforeRequestResult.cancel(
            f"Token budget exceeded for client IP {ip or 'unknown'}: {used}/{limit} tokens used."
        )
    return BeforeRequestResult.proceed()


async def setup_metering() -> None:
    await instrument_async(
        MeterOptions(
            emit_metric=record_metric_event,
            get_context_id=lambda: current_client_ip.get(),
            before_request=check_budget_before_request,
            agent_name="iga-assistant",
            api_key=settings.aden_api_key,
            server_url=settings.aden_api_url,
            fail_open=True,
        )
    )


async def teardown_metering() -> None:
    await uninstrument_async()
