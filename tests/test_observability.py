from pathlib import Path

from scripts.common import APP_URL
from tests.helpers import (
    collect_diagnostics,
    compose_logs,
    configure_app,
    configure_mock_service,
    get_response,
)


def test_logs_capture_useful_failure_context() -> None:
    configure_app(retry_attempts=0, enable_fallback=False)
    configure_mock_service(mode="error", error_status_code=500)

    response = get_response(f"{APP_URL}/proxy-data", timeout=4.0)
    assert response.status_code == 502

    app_logs = compose_logs("app")
    mock_logs = compose_logs("mock-service")

    assert "backend_response_error" in app_logs
    assert "error_response_returned" in mock_logs


def test_diagnostics_bundle_contains_expected_artifacts(tmp_path: Path) -> None:
    configure_app(retry_attempts=0, enable_fallback=False)
    configure_mock_service(mode="error", error_status_code=500)
    get_response(f"{APP_URL}/proxy-data", timeout=4.0)

    output_dir = tmp_path / "diagnostics-bundle"
    bundle_dir = collect_diagnostics(output_dir, "observability-check", pcap_duration=2)

    assert bundle_dir.exists()
    assert (output_dir / "commands" / "docker-compose-ps.txt").exists()
    assert (output_dir / "commands" / "docker-compose-logs.txt").exists()
    assert (output_dir / "services" / "app.log").exists()
    assert (output_dir / "services" / "mock-service.log").exists()
    assert (output_dir / "runtime" / "app-runtime-config.json").exists()
    assert (output_dir / "metadata.json").exists()
    assert any((output_dir / "captures").glob("*.pcap"))
