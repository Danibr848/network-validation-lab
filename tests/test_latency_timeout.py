from scripts.common import APP_URL
from tests.helpers import compose_logs, configure_app, configure_mock_service, get_response


def test_app_reports_timeout_when_backend_exceeds_deadline() -> None:
    configure_mock_service(mode="slow", delay_seconds=2.5)
    configure_app(request_timeout_seconds=0.5, retry_attempts=0, enable_fallback=False)

    response = get_response(f"{APP_URL}/proxy-data", timeout=4.0)
    payload = response.json()

    assert response.status_code == 504
    assert payload["status"] == "error"
    assert payload["failure_type"] == "timeout"

    logs = compose_logs("app")
    assert "backend_request_timeout" in logs

