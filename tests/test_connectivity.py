from scripts.common import APP_URL, MOCK_URL
from tests.helpers import get_json


def test_app_health_endpoint_is_available() -> None:
    payload = get_json(f"{APP_URL}/health")
    assert payload["status"] == "ok"
    assert payload["service"] == "app"


def test_mock_service_health_endpoint_is_available() -> None:
    payload = get_json(f"{MOCK_URL}/health")
    assert payload["status"] == "ok"
    assert payload["service"] == "mock-service"


def test_app_can_reach_mock_service() -> None:
    payload = get_json(f"{APP_URL}/proxy-data")
    assert payload["status"] == "success"
    assert payload["backend_response"]["source"] == "mock-service"

