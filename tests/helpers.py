import subprocess
from pathlib import Path

import requests

from scripts.collect_diagnostics import collect_diagnostics as collect_diagnostics_bundle
from scripts.common import APP_URL, MOCK_URL, ROOT_DIR, compose_command


def get_json(url: str, expected_status: int = 200, timeout: float = 5.0) -> dict:
    response = requests.get(url, timeout=timeout)
    assert response.status_code == expected_status, response.text
    return response.json()


def get_response(url: str, timeout: float = 5.0) -> requests.Response:
    return requests.get(url, timeout=timeout)


def post_json(url: str, payload: dict, expected_status: int = 200, timeout: float = 5.0) -> dict:
    response = requests.post(url, json=payload, timeout=timeout)
    assert response.status_code == expected_status, response.text
    return response.json()


def reset_app() -> dict:
    return post_json(f"{APP_URL}/admin/reset", payload={})


def reset_mock_service() -> dict:
    return post_json(f"{MOCK_URL}/admin/reset", payload={})


def configure_app(**overrides: object) -> dict:
    return post_json(f"{APP_URL}/admin/runtime-config", payload=overrides)


def configure_mock_service(**overrides: object) -> dict:
    return post_json(f"{MOCK_URL}/admin/behavior", payload=overrides)


def compose_exec(service: str, command_text: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        compose_command("exec", "-T", service, "sh", "-lc", command_text),
        cwd=ROOT_DIR,
        check=False,
        capture_output=True,
        text=True,
    )


def client_exec(command_text: str) -> subprocess.CompletedProcess[str]:
    return compose_exec("client", command_text)


def compose_logs(service: str) -> str:
    result = subprocess.run(
        compose_command("logs", "--no-color", service),
        cwd=ROOT_DIR,
        check=False,
        capture_output=True,
        text=True,
    )
    return result.stdout + result.stderr


def collect_diagnostics(output_dir: Path, scenario: str, pcap_duration: int = 0) -> Path:
    return collect_diagnostics_bundle(
        output_dir,
        scenario,
        reason="test helper request",
        pcap_duration=pcap_duration,
        source="test-helper",
    )
