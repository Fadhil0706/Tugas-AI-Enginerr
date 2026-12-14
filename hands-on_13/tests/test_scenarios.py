import json

import pytest

from app.adapter import parse_retry_after
from simulation import scenarios as S


def test_429_retry_after_then_200():
    r = S.retry_after_then_200()
    assert (r["http_status"], r["provider_calls"], r["planned_delays_s"]) == (200, 2, [3.0])
    assert r["themes_returned"]
    assert r["operation_event"]["retry_count"] == 1
    assert r["operation_event"]["usage_status"] == "partial"       # hanya percobaan terakhir melapor
    assert r["operation_event"]["input_tokens"] == 1500 and r["operation_event"]["output_tokens"] == 500
    assert r["operation_event"]["estimated_cost_usd"] == 0.00175
    assert r["operation_event"]["latency_ms"] >= 3000              # jeda simulasi ikut terhitung


def test_503_three_times_returns_fallback_without_themes():
    r = S.provider_503_x3()
    assert (r["http_status"], r["provider_calls"]) == (503, 3)
    assert len(r["planned_delays_s"]) == 2                          # tidak ada jeda setelah percobaan ke-3
    assert 1.0 <= r["planned_delays_s"][0] <= 1.1 and 2.0 <= r["planned_delays_s"][1] <= 2.2
    body = r["response_body"]
    assert "themes" not in body and body["request_id"]
    assert body["error"]["code"] == "analysis_unavailable"
    assert r["operation_event"]["input_tokens"] is None and r["operation_event"]["estimated_cost_usd"] is None


def test_401_single_call_502_safe_message():
    r = S.provider_401()
    assert (r["http_status"], r["provider_calls"], r["planned_delays_s"]) == (502, 1, [])
    assert "401" not in json.dumps(r["response_body"])


def test_foreign_evidence_id_rejected_502():
    r = S.foreign_evidence_id()
    assert (r["http_status"], r["provider_calls"]) == (502, 1)
    assert r["operation_event"]["reason"] == "foreign_evidence_id"
    assert "themes" not in r["response_body"]


def test_invalid_request_422_zero_provider_calls():
    r = S.invalid_request()
    assert (r["http_status"], r["provider_calls"]) == (422, 0)


def test_local_quota_exhausted_429_zero_provider_calls():
    r = S.local_quota_exhausted()
    assert (r["http_status"], r["provider_calls"], r["limiter_calls"]) == (429, 0, 1)
    assert r["response_headers"]["retry-after"] == "7"


def test_retry_after_over_budget_stops_before_waiting():
    r = S.retry_after_exceeds_budget()
    assert (r["http_status"], r["provider_calls"], r["planned_delays_s"]) == (503, 1, [])
    assert r["operation_event"]["reason"] == "retry_budget_exhausted"


def test_timeout_then_200_partial_usage():
    r = S.timeout_then_200()
    assert (r["http_status"], r["provider_calls"]) == (200, 2)
    assert r["operation_event"]["usage_status"] == "partial"
    assert r["operation_event"]["usage_uncertain_attempts"] == 1


def test_budget_stops_retry_after_two_timeouts():
    r = S.timeout_budget_exhausted()
    assert (r["http_status"], r["provider_calls"]) == (503, 2)      # percobaan ke-3 tidak dijadwalkan
    assert r["operation_event"]["reason"] == "retry_budget_exhausted"


def test_connection_error_is_retried():
    r = S.connection_error_then_200()
    assert (r["http_status"], r["provider_calls"]) == (200, 2)


def test_same_request_id_everywhere_and_one_operation_event():
    for fn in S.ALL:
        r = fn()
        rid = r["operation_event"]["request_id"]
        assert all(e["request_id"] == rid for e in r["attempt_events"])
        assert r["response_headers"]["x-request-id"] == rid


def test_logs_never_contain_secrets_or_review_text():
    for fn in S.ALL:
        r = fn()
        blob = json.dumps(r["attempt_events"] + [r["operation_event"]], ensure_ascii=False)
        for review in S.VALID_BODY["reviews"]:
            assert review["text"] not in blob
        for banned in ("Authorization", "Bearer", "api_key", "Ulasan:"):
            assert banned not in blob


@pytest.mark.parametrize("raw,expected", [("3", 3.0), (" 10 ", 10.0), ("abc", None),
                                          ("-5", None), ("Wed, 21 Oct 2026 07:28:00 GMT", None)])
def test_parse_retry_after(raw, expected):
    assert parse_retry_after({"Retry-After": raw}) == expected
