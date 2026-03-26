import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .collect_diagnostics import collect_diagnostics
from .common import (
    APP_URL,
    DIAGNOSTICS_DIR,
    MOCK_URL,
    PROJECT_ENV,
    compose_command,
    http_json,
    reset_control_planes,
    run_command,
    slugify,
    utc_timestamp,
    wait_for_lab,
)


@dataclass(frozen=True)
class DemoScenario:
    name: str
    title: str
    description: str
    expected_outcome: str
    runner: Callable[[], dict[str, Any]]


def print_header(scenario: DemoScenario) -> None:
    print(f"[demo] Scenario: {scenario.title}")
    print(f"[demo] Description: {scenario.description}")
    print(f"[demo] Expected outcome: {scenario.expected_outcome}")


def print_step(message: str) -> None:
    print(f"[demo] {message}")


def print_response(label: str, response: dict[str, Any]) -> None:
    print(f"[demo] {label}:")
    print(json.dumps(response, indent=2, sort_keys=True))


def scenario_latency() -> dict[str, Any]:
    print_step("Injecting backend latency and tightening the app timeout.")
    http_json(
        "POST",
        f"{MOCK_URL}/admin/behavior",
        payload={"mode": "slow", "delay_seconds": 2.5},
        timeout=3.0,
    )
    http_json(
        "POST",
        f"{APP_URL}/admin/runtime-config",
        payload={"request_timeout_seconds": 0.5, "retry_attempts": 0, "enable_fallback": False},
        timeout=3.0,
    )
    response = http_json("GET", f"{APP_URL}/proxy-data", timeout=4.0)
    return {
        "app_response": response,
        "expected_http_status": 504,
        "expected_failure_type": "timeout",
    }


def scenario_outage() -> dict[str, Any]:
    print_step("Stopping mock-service to simulate a dependency outage.")
    run_command(compose_command("stop", "mock-service"), check=True, capture_output=False)
    response = http_json("GET", f"{APP_URL}/proxy-data", timeout=4.0)
    return {
        "app_response": response,
        "expected_http_status": 502,
        "expected_failure_type": "connect_error",
    }


def scenario_transient_error() -> dict[str, Any]:
    print_step("Injecting one transient backend error and enabling retries in app.")
    http_json(
        "POST",
        f"{MOCK_URL}/admin/behavior",
        payload={"transient_failures_remaining": 1, "error_status_code": 500},
        timeout=3.0,
    )
    http_json(
        "POST",
        f"{APP_URL}/admin/runtime-config",
        payload={"request_timeout_seconds": 1.0, "retry_attempts": 2, "retry_backoff_seconds": 0.1},
        timeout=3.0,
    )
    response = http_json("GET", f"{APP_URL}/proxy-data", timeout=4.0)
    return {
        "app_response": response,
        "expected_http_status": 200,
        "expected_result": "retry_success",
    }


def scenario_degraded_service() -> dict[str, Any]:
    print_step("Switching the backend into degraded-service mode.")
    http_json(
        "POST",
        f"{MOCK_URL}/admin/behavior",
        payload={"mode": "degraded"},
        timeout=3.0,
    )
    http_json(
        "POST",
        f"{APP_URL}/admin/runtime-config",
        payload={"retry_attempts": 0, "enable_fallback": False},
        timeout=3.0,
    )
    response = http_json("GET", f"{APP_URL}/proxy-data", timeout=4.0)
    return {
        "app_response": response,
        "expected_http_status": 200,
        "expected_backend_mode": "degraded",
    }


SCENARIOS = {
    "latency": DemoScenario(
        name="latency",
        title="Latency and timeout handling",
        description="The backend sleeps longer than the app timeout so the proxy path fails deterministically.",
        expected_outcome="The app should return a controlled timeout response and diagnostics should contain timeout logs.",
        runner=scenario_latency,
    ),
    "outage": DemoScenario(
        name="outage",
        title="Dependency outage",
        description="The backend container is stopped to simulate a hard dependency outage.",
        expected_outcome="The app should return a controlled connect error while diagnostics capture the stopped-service state.",
        runner=scenario_outage,
    ),
    "transient-error": DemoScenario(
        name="transient-error",
        title="Transient error with retry recovery",
        description="The backend fails once with HTTP 500 and then recovers on the next attempt.",
        expected_outcome="The app should recover through retry and return success with multiple attempts recorded in the payload.",
        runner=scenario_transient_error,
    ),
    "degraded-service": DemoScenario(
        name="degraded-service",
        title="Degraded service behavior",
        description="The backend stays available but serves degraded data to simulate partial-service operation.",
        expected_outcome="The app should stay available and surface the degraded backend payload for validation.",
        runner=scenario_degraded_service,
    ),
}


def prepare_lab() -> None:
    print_step("Ensuring the lab is up and healthy.")
    run_command(compose_command("up", "-d", "--build", "--wait"), check=True, capture_output=False)
    wait_for_lab()
    reset_control_planes()


def restore_environment() -> None:
    print_step("Restoring the lab to a healthy state.")
    run_command(compose_command("start", "mock-service"), check=False, capture_output=False)
    wait_for_lab()
    reset_control_planes()


def run_demo_scenario(scenario: DemoScenario, pcap_duration: int) -> Path:
    print_header(scenario)
    result = scenario.runner()
    print_response("Observed response", result["app_response"])

    bundle_dir = DIAGNOSTICS_DIR / f"{utc_timestamp()}-demo-{slugify(scenario.name)}"
    print_step(f"Collecting diagnostics bundle into {bundle_dir}")
    collect_diagnostics(
        bundle_dir,
        f"demo-{scenario.name}",
        reason=scenario.expected_outcome,
        pcap_duration=pcap_duration,
        source="demo",
        extra_metadata={
            "demo_title": scenario.title,
            "description": scenario.description,
            "expected_outcome": scenario.expected_outcome,
            "result": result,
        },
    )
    return bundle_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="Trigger a reproducible demo scenario.")
    parser.add_argument("--mode", choices=sorted(SCENARIOS), default="outage")
    parser.add_argument(
        "--pcap-duration",
        type=int,
        default=int(PROJECT_ENV.get("NVL_DEMO_PCAP_DURATION_SECONDS", "4")),
    )
    args = parser.parse_args()

    prepare_lab()
    scenario = SCENARIOS[args.mode]
    bundle_dir = None
    try:
        bundle_dir = run_demo_scenario(scenario, args.pcap_duration)
    finally:
        restore_environment()

    print_step("Demo completed.")
    if bundle_dir is not None:
        print_step(f"Diagnostics bundle: {bundle_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
