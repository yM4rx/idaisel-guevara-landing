from types import SimpleNamespace

from aden import BeforeRequestAction

from app.config import settings
from app.metering import (
    check_budget_before_request,
    current_client_ip,
    get_ip_token_total,
    record_metric_event,
)


def _event(total_tokens=None, input_tokens=0, output_tokens=0):
    return SimpleNamespace(
        total_tokens=total_tokens,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
    )


def test_token_usage_is_attributed_per_ip(temp_db, monkeypatch):
    monkeypatch.setattr(settings, "max_tokens_per_ip", 10_000)
    ip = "198.51.100.7"

    token = current_client_ip.set(ip)
    try:
        record_metric_event(_event(total_tokens=40, input_tokens=30, output_tokens=10))
        # Fallback to input_tokens + output_tokens when total_tokens is missing/None.
        record_metric_event(_event(total_tokens=None, input_tokens=20, output_tokens=15))
    finally:
        current_client_ip.reset(token)

    assert get_ip_token_total(ip) == 75
    assert get_ip_token_total("198.51.100.99") == 0


def test_budget_enforcement_cancels_once_max_tokens_exceeded(temp_db, monkeypatch):
    monkeypatch.setattr(settings, "max_tokens_per_ip", 100)
    ip = "203.0.113.5"

    token = current_client_ip.set(ip)
    try:
        record_metric_event(_event(total_tokens=60, input_tokens=40, output_tokens=20))
        below = check_budget_before_request({}, None)
        assert below.action == BeforeRequestAction.PROCEED

        record_metric_event(_event(total_tokens=50, input_tokens=30, output_tokens=20))
        assert get_ip_token_total(ip) == 110
        over = check_budget_before_request({}, None)
        assert over.action == BeforeRequestAction.CANCEL
    finally:
        current_client_ip.reset(token)


def test_different_ips_have_independent_budgets(temp_db, monkeypatch):
    monkeypatch.setattr(settings, "max_tokens_per_ip", 100)
    ip_a = "192.0.2.1"
    ip_b = "192.0.2.2"

    token_a = current_client_ip.set(ip_a)
    try:
        record_metric_event(_event(total_tokens=150, input_tokens=100, output_tokens=50))
        result_a = check_budget_before_request({}, None)
    finally:
        current_client_ip.reset(token_a)

    token_b = current_client_ip.set(ip_b)
    try:
        record_metric_event(_event(total_tokens=30, input_tokens=20, output_tokens=10))
        result_b = check_budget_before_request({}, None)
    finally:
        current_client_ip.reset(token_b)

    assert result_a.action == BeforeRequestAction.CANCEL
    assert result_b.action == BeforeRequestAction.PROCEED
    assert get_ip_token_total(ip_a) == 150
    assert get_ip_token_total(ip_b) == 30
