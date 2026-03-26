from scripts.common import APP_URL
from tests.helpers import client_exec, compose_logs, configure_app, get_response


def test_client_container_resolves_service_names_via_docker_dns() -> None:
    result = client_exec("getent hosts app mock-service")
    assert result.returncode == 0, result.stderr
    assert "app" in result.stdout
    assert "mock-service" in result.stdout


def test_app_reports_dns_resolution_failure_for_invalid_backend_host() -> None:
    configure_app(backend_base_url="http://missing-backend:8081", retry_attempts=0, enable_fallback=False)

    response = get_response(f"{APP_URL}/proxy-data", timeout=4.0)
    payload = response.json()

    assert response.status_code == 502
    assert payload["status"] == "error"
    assert payload["failure_type"] == "connect_error"
    assert payload["backend_url"] == "http://missing-backend:8081"

    logs = compose_logs("app")
    assert "backend_request_connect_error" in logs

