import argparse
from pathlib import Path

from .demo_failure import SCENARIOS, prepare_lab, restore_environment, run_demo_scenario
from .common import PROJECT_ENV


def print_walkthrough(message: str) -> None:
    print(f"[walkthrough] {message}")


def print_follow_up(bundle_dir: Path) -> None:
    print_walkthrough("Open these files next to explain the result clearly:")
    print_walkthrough(f"1. {bundle_dir / 'bundle-summary.md'}")
    print_walkthrough(f"2. {bundle_dir / 'metadata.json'}")
    print_walkthrough(f"3. {bundle_dir / 'commands' / 'docker-compose-ps.txt'}")
    print_walkthrough(f"4. {bundle_dir / 'services' / 'app.log'}")
    print_walkthrough(f"5. {bundle_dir / 'runtime' / 'mock-health.json'}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a guided showcase demo for network-validation-lab.")
    parser.add_argument("--mode", choices=sorted(SCENARIOS), default="outage")
    parser.add_argument(
        "--pcap-duration",
        type=int,
        default=int(PROJECT_ENV.get("NVL_DEMO_PCAP_DURATION_SECONDS", "4")),
    )
    args = parser.parse_args()

    print_walkthrough("Starting guided demo.")
    print_walkthrough("This walkthrough is optimized for a 2-3 minute portfolio or interview explanation.")
    print_walkthrough("Step 1: ensure the lab is healthy.")
    prepare_lab()

    scenario = SCENARIOS[args.mode]
    print_walkthrough(f"Step 2: run the most relevant scenario: {scenario.title}.")
    bundle_dir = None
    try:
        bundle_dir = run_demo_scenario(scenario, args.pcap_duration)
    finally:
        print_walkthrough("Step 3: restore the lab so the repo remains ready for the next demo.")
        restore_environment()

    print_walkthrough("Step 4: open the generated diagnostics and explain what failed, how it was detected, and what evidence was collected.")
    if bundle_dir is not None:
        print_follow_up(bundle_dir)
    print_walkthrough("Guided demo completed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
