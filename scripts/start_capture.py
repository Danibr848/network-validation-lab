import argparse
import json
import shlex
from pathlib import Path

from .common import CAPTURES_DIR, compose_command, ensure_directory, run_command, write_json


def main() -> int:
    parser = argparse.ArgumentParser(description="Start a tcpdump capture in the client container.")
    parser.add_argument("--name", default="live-capture")
    parser.add_argument("--filter", default="port 53 or port 8080 or port 8081")
    args = parser.parse_args()

    ensure_directory(CAPTURES_DIR)
    pcap_rel = f"/artifacts/captures/{args.name}.pcap"
    log_rel = f"/artifacts/captures/{args.name}.log"
    command_text = (
        "mkdir -p /artifacts/captures && "
        f"nohup tcpdump -i eth0 -nn -s 0 -w {shlex.quote(pcap_rel)} {shlex.quote(args.filter)} "
        f">{shlex.quote(log_rel)} 2>&1 & echo $!"
    )
    result = run_command(
        compose_command("exec", "-T", "client", "sh", "-lc", command_text),
        check=True,
    )
    pid = result.stdout.strip().splitlines()[-1]
    state_path = CAPTURES_DIR / f"{args.name}.json"
    write_json(
        state_path,
        {
            "name": args.name,
            "pid": pid,
            "pcap_path": pcap_rel,
            "log_path": log_rel,
            "filter": args.filter,
        },
    )
    print(json.dumps({"status": "started", "pid": pid, "state_path": str(state_path)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

