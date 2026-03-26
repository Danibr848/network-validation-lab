import argparse
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from .common import (
    APP_URL,
    CAPTURES_DIR,
    DIAGNOSTICS_DIR,
    MOCK_URL,
    capture_command_output,
    compose_command,
    ensure_directory,
    http_json,
    list_relative_files,
    slugify,
    utc_timestamp,
    write_json,
    write_text,
)


def create_short_pcap(output_dir: Path, scenario: str, duration_seconds: int) -> str | None:
    ensure_directory(CAPTURES_DIR)
    capture_name = f"{utc_timestamp()}-{slugify(scenario)}.pcap"
    container_path = f"/artifacts/captures/{capture_name}"
    host_path = CAPTURES_DIR / capture_name
    capture_filter = "port 53 or port 8080 or port 8081"
    command = compose_command(
        "exec",
        "-T",
        "client",
        "sh",
        "-lc",
        f"timeout {duration_seconds}s tcpdump -i eth0 -nn -s 0 -w {container_path} '{capture_filter}'",
    )
    process = None
    try:
        process = subprocess.Popen(command, text=True)
        time.sleep(1.0)
        http_json("GET", f"{APP_URL}/health", timeout=2.0)
        http_json("GET", f"{APP_URL}/proxy-data", timeout=3.0)
        process.wait(timeout=duration_seconds + 8)
    except Exception:  # noqa: BLE001
        if process is not None:
            process.kill()
    if not host_path.exists():
        return None

    local_copy = output_dir / "captures" / capture_name
    ensure_directory(local_copy.parent)
    shutil.copy2(host_path, local_copy)
    return str(local_copy)


def build_bundle_layout(output_dir: Path) -> dict[str, Path]:
    return {
        "root": ensure_directory(output_dir),
        "commands": ensure_directory(output_dir / "commands"),
        "services": ensure_directory(output_dir / "services"),
        "runtime": ensure_directory(output_dir / "runtime"),
        "captures": ensure_directory(output_dir / "captures"),
    }


def render_bundle_overview(metadata: dict[str, Any]) -> str:
    lines = [
        "# Diagnostics Bundle",
        "",
        f"- Bundle ID: `{metadata['bundle_id']}`",
        f"- Scenario: `{metadata['scenario']}`",
        f"- Timestamp (UTC): `{metadata['timestamp_utc']}`",
        f"- Source: `{metadata['source']}`",
        f"- Reason: {metadata.get('reason') or 'n/a'}",
        f"- Pcap generated: `{metadata['pcap_generated']}`",
        "",
        "## Key Files",
        "",
        "- `commands/docker-compose-ps.txt`",
        "- `commands/docker-compose-config.txt`",
        "- `commands/docker-compose-logs.txt`",
        "- `services/app.log`",
        "- `services/mock-service.log`",
        "- `services/client.log`",
        "- `runtime/app-health.json`",
        "- `runtime/app-runtime-config.json`",
        "- `runtime/mock-health.json`",
        "- `runtime/mock-behavior.json`",
        "- `metadata.json`",
        "",
    ]
    return "\n".join(lines)


def collect_diagnostics(
    output_dir: Path,
    scenario: str,
    reason: str | None,
    pcap_duration: int,
    *,
    source: str = "manual",
    extra_metadata: dict[str, Any] | None = None,
) -> Path:
    timestamp = utc_timestamp()
    bundle_id = f"{timestamp}-{slugify(scenario)}"
    layout = build_bundle_layout(output_dir)
    commands_dir = layout["commands"]
    services_dir = layout["services"]
    runtime_dir = layout["runtime"]

    capture_command_output(compose_command("ps"), commands_dir / "docker-compose-ps.txt")
    capture_command_output(compose_command("config"), commands_dir / "docker-compose-config.txt")
    capture_command_output(
        compose_command("logs", "--no-color"),
        commands_dir / "docker-compose-logs.txt",
    )
    capture_command_output(compose_command("logs", "--no-color", "app"), services_dir / "app.log")
    capture_command_output(
        compose_command("logs", "--no-color", "mock-service"),
        services_dir / "mock-service.log",
    )
    capture_command_output(
        compose_command("logs", "--no-color", "client"),
        services_dir / "client.log",
    )
    capture_command_output(
        compose_command("exec", "-T", "client", "sh", "-lc", "cat /etc/resolv.conf"),
        runtime_dir / "client-resolv-conf.txt",
    )
    capture_command_output(
        compose_command("exec", "-T", "client", "sh", "-lc", "getent hosts app mock-service"),
        runtime_dir / "client-getent-hosts.txt",
    )
    capture_command_output(
        compose_command("exec", "-T", "client", "sh", "-lc", "nslookup app && nslookup mock-service"),
        runtime_dir / "client-nslookup.txt",
    )
    capture_command_output(
        compose_command("exec", "-T", "client", "sh", "-lc", "ip addr && echo && ip route"),
        runtime_dir / "client-networking.txt",
    )

    app_health = http_json("GET", f"{APP_URL}/health", timeout=3.0)
    app_runtime = http_json("GET", f"{APP_URL}/admin/runtime-config", timeout=3.0)
    mock_health = http_json("GET", f"{MOCK_URL}/health", timeout=3.0)
    mock_behavior = http_json("GET", f"{MOCK_URL}/admin/behavior", timeout=3.0)
    write_json(runtime_dir / "app-health.json", app_health)
    write_json(runtime_dir / "app-runtime-config.json", app_runtime)
    write_json(runtime_dir / "mock-health.json", mock_health)
    write_json(runtime_dir / "mock-behavior.json", mock_behavior)

    pcap_path = None
    if pcap_duration > 0:
        pcap_path = create_short_pcap(output_dir, scenario, pcap_duration)

    metadata = {
        "bundle_id": bundle_id,
        "scenario": scenario,
        "reason": reason,
        "source": source,
        "timestamp_utc": timestamp,
        "app_url": APP_URL,
        "mock_url": MOCK_URL,
        "bundle_dir": str(output_dir),
        "pcap_requested_seconds": pcap_duration,
        "pcap_generated": bool(pcap_path),
        "pcap_path": pcap_path,
        "service_snapshots": {
            "app_health_status": app_health.get("status_code"),
            "mock_health_status": mock_health.get("status_code"),
        },
    }
    if extra_metadata:
        metadata["extra"] = extra_metadata

    write_json(output_dir / "metadata.json", metadata)
    write_text(output_dir / "bundle-summary.md", render_bundle_overview(metadata))
    metadata["generated_files"] = list_relative_files(output_dir)
    write_json(output_dir / "metadata.json", metadata)
    return output_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect diagnostics for network-validation-lab.")
    parser.add_argument("--scenario", default="manual-diagnostics")
    parser.add_argument("--reason", default=None)
    parser.add_argument("--pcap-duration", type=int, default=0)
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--source", default="manual")
    args = parser.parse_args()

    output_dir = args.output_dir or (DIAGNOSTICS_DIR / f"{utc_timestamp()}-{slugify(args.scenario)}")
    final_dir = collect_diagnostics(
        output_dir,
        args.scenario,
        args.reason,
        args.pcap_duration,
        source=args.source,
    )
    print(f"Diagnostics bundle created at {final_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
