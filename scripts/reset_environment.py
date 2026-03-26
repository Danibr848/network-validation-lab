import argparse

from .common import (
    ARTIFACTS_DIR,
    APP_URL,
    DIAGNOSTICS_DIR,
    TEST_RUNS_DIR,
    CAPTURES_DIR,
    clear_directory,
    compose_command,
    reset_control_planes,
    run_command,
    wait_for_lab,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Reset lab state and optionally clean artifacts.")
    parser.add_argument("--compose-down", action="store_true")
    parser.add_argument("--compose-recreate", action="store_true")
    parser.add_argument("--clean-artifacts", action="store_true")
    args = parser.parse_args()

    if args.compose_down:
        run_command(compose_command("down", "--remove-orphans"), check=False, capture_output=False)

    if args.compose_recreate:
        run_command(compose_command("down", "--remove-orphans"), check=False, capture_output=False)
        run_command(compose_command("up", "-d", "--build", "--wait"), check=True, capture_output=False)

    try:
        wait_for_lab()
        reset_control_planes()
    except Exception:  # noqa: BLE001
        pass

    if args.clean_artifacts:
        clear_directory(CAPTURES_DIR)
        clear_directory(DIAGNOSTICS_DIR)
        clear_directory(TEST_RUNS_DIR)

    print(f"Lab reset completed for {APP_URL}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

