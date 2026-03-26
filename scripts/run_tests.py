import argparse
import os
import sys
from pathlib import Path

from .collect_diagnostics import collect_diagnostics
from .common import (
    TEST_RUNS_DIR,
    compose_command,
    ensure_directory,
    reset_control_planes,
    run_command,
    utc_timestamp,
    wait_for_lab,
    write_json,
)
from .summarize_results import build_run_summary, discover_artifacts, write_summary_outputs


def write_fallback_summary(run_dir: Path) -> dict:
    summary = {
        "run_dir": str(run_dir),
        "tests": 0,
        "failures": 0,
        "errors": 1,
        "skipped": 0,
        "duration_seconds": 0,
        "cases": [],
        "scenarios": [],
        "artifacts": discover_artifacts(run_dir),
        "note": "JUnit report missing.",
    }
    write_summary_outputs(run_dir, summary, run_dir / "summary.md", run_dir / "summary.json")
    return summary


def publish_latest_run(run_dir: Path, summary: dict) -> None:
    write_summary_outputs(
        run_dir,
        summary,
        TEST_RUNS_DIR / "summary.md",
        TEST_RUNS_DIR / "summary.json",
    )
    write_json(
        TEST_RUNS_DIR / "latest-run.json",
        {
            "run_dir": str(run_dir),
            "timestamp_utc": utc_timestamp(),
        },
    )


def build_and_publish_summary(run_dir: Path, junit_path: Path) -> None:
    if junit_path.exists():
        summary = build_run_summary(run_dir, junit_path)
    else:
        summary = write_fallback_summary(run_dir)
    write_summary_outputs(run_dir, summary, run_dir / "summary.md", run_dir / "summary.json")
    publish_latest_run(run_dir, summary)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run pytest against the network-validation-lab.")
    parser.add_argument("--skip-compose-up", action="store_true")
    parser.add_argument("--pcap-duration", type=int, default=0)
    args, pytest_args = parser.parse_known_args()

    if not args.skip_compose_up:
        run_command(compose_command("up", "-d", "--build", "--wait"), check=True, capture_output=False)

    wait_for_lab()
    reset_control_planes()

    run_dir = ensure_directory(TEST_RUNS_DIR / utc_timestamp())
    junit_path = run_dir / "junit.xml"

    env = os.environ.copy()
    env["NVL_TEST_RUN_DIR"] = str(run_dir)
    env["NVL_AUTO_PCAP_ON_FAILURE"] = env.get("NVL_AUTO_PCAP_ON_FAILURE", "true")
    env["NVL_DIAGNOSTIC_PCAP_DURATION_SECONDS"] = str(args.pcap_duration)

    pytest_command = [
        sys.executable,
        "-m",
        "pytest",
        "-vv",
        "--junitxml",
        str(junit_path),
        *pytest_args,
    ]
    result = run_command(pytest_command, check=False, capture_output=False, env=env)

    if result.returncode != 0:
        collect_diagnostics(
            run_dir / "session-diagnostics" / "session-failure",
            "session-failure",
            reason=f"pytest exited with status {result.returncode}",
            pcap_duration=args.pcap_duration,
            source="pytest-session",
            extra_metadata={"exit_code": result.returncode},
        )

    build_and_publish_summary(run_dir, junit_path)

    print(f"Test run completed. Run directory: {run_dir}")
    print(f"Latest summary: {TEST_RUNS_DIR / 'summary.md'}")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
