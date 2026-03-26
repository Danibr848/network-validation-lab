from scripts.common import APP_URL
from tests.helpers import configure_mock_service, get_json


def test_proxy_data_returns_valid_payload_when_services_are_healthy() -> None:
    payload = get_json(f"{APP_URL}/proxy-data")
    assert payload["status"] == "success"
    assert payload["attempts"] == 1
    assert payload["backend_response"]["data"]["network_profile"] == "edge-home-lab"


def test_proxy_data_surfaces_degraded_backend_state() -> None:
    configure_mock_service(mode="degraded")
    payload = get_json(f"{APP_URL}/proxy-data")
    assert payload["status"] == "success"
    assert payload["backend_response"]["degraded"] is True
    assert payload["backend_response"]["mode"] == "degraded"

