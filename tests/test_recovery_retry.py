from scripts.common import APP_URL
from tests.helpers import configure_app, configure_mock_service, get_response


def test_retry_recovers_after_transient_backend_failure() -> None:
    configure_app(request_timeout_seconds=1.0, retry_attempts=2, retry_backoff_seconds=0.1)
    configure_mock_service(transient_failures_remaining=1, error_status_code=500)

    response = get_response(f"{APP_URL}/proxy-data", timeout=5.0)
    payload = response.json()

    assert response.status_code == 200
    assert payload["status"] == "success"
    assert payload["attempts"] == 2
    assert payload["retried"] is True


def test_service_recovers_after_backend_is_restored() -> None:
    configure_app(retry_attempts=0, enable_fallback=False)
    configure_mock_service(mode="error", error_status_code=500)

    first_response = get_response(f"{APP_URL}/proxy-data", timeout=4.0)
    assert first_response.status_code == 502

    configure_mock_service(mode="normal")
    second_response = get_response(f"{APP_URL}/proxy-data", timeout=4.0)
    second_payload = second_response.json()

    assert second_response.status_code == 200
    assert second_payload["status"] == "success"

