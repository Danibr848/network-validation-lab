import argparse
import json

from .common import CAPTURES_DIR, compose_command, run_command


def main() -> int:
    parser = argparse.ArgumentParser(description="Stop a tcpdump capture in the client container.")
    parser.add_argument("--name", default="live-capture")
    args = parser.parse_args()

    state_path = CAPTURES_DIR / f"{args.name}.json"
    if not state_path.exists():
        raise SystemExit(f"Capture state not found: {state_path}")

    state = json.loads(state_path.read_text(encoding="utf-8"))
    pid = state["pid"]
    run_command(
        compose_command("exec", "-T", "client", "sh", "-lc", f"kill -INT {pid} || true"),
        check=False,
    )
    print(json.dumps({"status": "stopped", "name": args.name, "pid": pid}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

