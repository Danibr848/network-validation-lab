import os
from pathlib import Path

import pytest

from scripts.collect_diagnostics import collect_diagnostics
from scripts.common import (
    PROJECT_ENV,
    TEST_RUNS_DIR,
    ensure_directory,
    reset_control_planes,
    slugify,
    utc_timestamp,
    wait_for_lab,
)


@pytest.fixture(scope="session", autouse=True)
def lab_ready() -> None:
    """Ensure the compose-based lab is reachable before the suite starts."""
    wait_for_lab()
    reset_control_planes()


@pytest.fixture(autouse=True)
def reset_state_between_tests() -> None:
    """Keep each test deterministic by resetting both service control planes."""
    reset_control_planes()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[None]):
    outcome = yield
    report = outcome.get_result()
    setattr(item, f"rep_{report.when}", report)


@pytest.fixture(autouse=True)
def collect_failure_diagnostics(request: pytest.FixtureRequest):
    """Capture a diagnostics bundle automatically when a test fails in the call phase."""
    yield
    report = getattr(request.node, "rep_call", None)
    if report is None or not report.failed:
        return

    auto_capture_enabled = (
        os.getenv(
            "NVL_AUTO_PCAP_ON_FAILURE",
            PROJECT_ENV.get("NVL_AUTO_PCAP_ON_FAILURE", "true"),
        ).lower()
        == "true"
    )
    pcap_duration = 0
    if auto_capture_enabled:
        pcap_duration = int(
            os.getenv(
                "NVL_DIAGNOSTIC_PCAP_DURATION_SECONDS",
                PROJECT_ENV.get("NVL_DIAGNOSTIC_PCAP_DURATION_SECONDS", "0"),
            )
        )

    run_dir = Path(os.getenv("NVL_TEST_RUN_DIR", TEST_RUNS_DIR / f"adhoc-{utc_timestamp()}"))
    failure_dir = ensure_directory(run_dir / "failed-tests" / slugify(request.node.nodeid))
    collect_diagnostics(
        failure_dir,
        request.node.nodeid,
        reason=str(report.longrepr),
        pcap_duration=pcap_duration,
        source="pytest-failure",
        extra_metadata={
            "nodeid": request.node.nodeid,
            "phase": report.when,
            "outcome": report.outcome,
        },
    )
