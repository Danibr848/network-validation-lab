import json
import os
import re
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib import error, request


ROOT_DIR = Path(__file__).resolve().parents[1]
ARTIFACTS_DIR = ROOT_DIR / "artifacts"
CAPTURES_DIR = ARTIFACTS_DIR / "captures"
DIAGNOSTICS_DIR = ARTIFACTS_DIR / "diagnostics"
TEST_RUNS_DIR = ARTIFACTS_DIR / "test-runs"


def load_project_env() -> dict[str, str]:
    values: dict[str, str] = {}
    for candidate in (ROOT_DIR / ".env", ROOT_DIR / ".env.example"):
        if not candidate.exists():
            continue
        for line in candidate.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            values[key.strip()] = value.strip()
        if candidate.name == ".env":
            break

    values.update(
        {
            key: value
            for key, value in os.environ.items()
            if key.startswith("APP_") or key.startswith("MOCK_") or key.startswith("NVL_")
        }
    )
    return values


PROJECT_ENV = load_project_env()
APP_PORT = PROJECT_ENV.get("APP_PORT", "8080")
MOCK_SERVICE_PORT = PROJECT_ENV.get("MOCK_SERVICE_PORT", "8081")
APP_URL = PROJECT_ENV.get("NVL_APP_URL", f"http://127.0.0.1:{APP_PORT}")
MOCK_URL = PROJECT_ENV.get("NVL_MOCK_URL", f"http://127.0.0.1:{MOCK_SERVICE_PORT}")


def ensure_directory(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip()).strip("-").lower()
    return slug or "event"


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def compose_command(*args: str) -> list[str]:
    return ["docker", "compose", *args]


def run_command(
    command: list[str],
    *,
    cwd: Path | None = None,
    check: bool = True,
    capture_output: bool = True,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.run(
        command,
        cwd=cwd or ROOT_DIR,
        check=check,
        capture_output=capture_output,
        text=True,
        env=merged_env,
    )


def write_text(path: Path, content: str) -> None:
    ensure_directory(path.parent)
    path.write_text(content, encoding="utf-8")


def write_json(path: Path, payload: Any) -> None:
    write_text(path, json.dumps(payload, indent=2, sort_keys=True))


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def capture_command_output(
    command: list[str],
    output_path: Path,
    *,
    allow_failure: bool = True,
    cwd: Path | None = None,
) -> int:
    try:
        result = run_command(command, cwd=cwd, check=not allow_failure)
        body = result.stdout
        if result.stderr:
            body = f"{body}\n[stderr]\n{result.stderr}"
        exit_code = result.returncode
    except subprocess.CalledProcessError as exc:
        exit_code = exc.returncode
        body = exc.stdout or ""
        if exc.stderr:
            body = f"{body}\n[stderr]\n{exc.stderr}"

    prefix = f"$ {' '.join(command)}\n"
    write_text(output_path, f"{prefix}\n{body}".strip() + "\n")
    return exit_code


def http_json(
    method: str,
    url: str,
    payload: dict[str, Any] | None = None,
    timeout: float = 5.0,
) -> dict[str, Any]:
    body = None
    headers = {"Content-Type": "application/json"}
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")

    req = request.Request(url=url, method=method.upper(), data=body, headers=headers)
    try:
        with request.urlopen(req, timeout=timeout) as response:
            content = response.read().decode("utf-8")
            return {
                "ok": True,
                "status_code": response.status,
                "body": json.loads(content) if content else {},
            }
    except error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        parsed: Any = raw
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            pass
        return {
            "ok": False,
            "status_code": exc.code,
            "body": parsed,
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "status_code": None,
            "body": {"error": str(exc)},
        }


def wait_for_http(
    url: str,
    *,
    timeout_seconds: float = 60.0,
    interval_seconds: float = 1.0,
) -> None:
    deadline = time.time() + timeout_seconds
    last_response: dict[str, Any] | None = None
    while time.time() < deadline:
        last_response = http_json("GET", url, timeout=2.0)
        if last_response.get("ok"):
            return
        time.sleep(interval_seconds)
    raise TimeoutError(f"Timed out waiting for {url}. Last response: {last_response}")


def wait_for_lab() -> None:
    wait_for_http(f"{MOCK_URL}/health")
    wait_for_http(f"{APP_URL}/health")


def reset_control_planes() -> None:
    http_json("POST", f"{APP_URL}/admin/reset", payload={})
    http_json("POST", f"{MOCK_URL}/admin/reset", payload={})


def clear_directory(directory: Path) -> None:
    ensure_directory(directory)
    for item in directory.iterdir():
        if item.name == ".gitkeep":
            continue
        if item.is_dir():
            shutil.rmtree(item)
        else:
            item.unlink()


def list_relative_files(root: Path) -> list[str]:
    if not root.exists():
        return []
    return sorted(
        str(path.relative_to(root)).replace("\\", "/")
        for path in root.rglob("*")
        if path.is_file()
    )


def find_latest_directory(root: Path) -> Path | None:
    if not root.exists():
        return None
    directories = [path for path in root.iterdir() if path.is_dir()]
    if not directories:
        return None
    return max(directories, key=lambda path: path.stat().st_mtime)
