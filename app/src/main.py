import logging
import os
import threading
import time
from typing import Any, Dict

import httpx
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .logging_utils import configure_logger, log_event


logger = configure_logger("app")
app = FastAPI(title="network-validation-lab app", version="1.0.0")
runtime_lock = threading.RLock()


def parse_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


def build_default_config() -> Dict[str, Any]:
    return {
        "backend_base_url": os.getenv("APP_BACKEND_BASE_URL", "http://mock-service:8081"),
        "request_timeout_seconds": float(os.getenv("APP_REQUEST_TIMEOUT_SECONDS", "1.0")),
        "retry_attempts": int(os.getenv("APP_RETRY_ATTEMPTS", "2")),
        "retry_backoff_seconds": float(os.getenv("APP_RETRY_BACKOFF_SECONDS", "0.25")),
        "enable_fallback": parse_bool(os.getenv("APP_ENABLE_FALLBACK", "false")),
    }


runtime_config: Dict[str, Any] = build_default_config()


class RuntimeConfigUpdate(BaseModel):
    backend_base_url: str | None = None
    request_timeout_seconds: float | None = Field(default=None, ge=0.05, le=30)
    retry_attempts: int | None = Field(default=None, ge=0, le=10)
    retry_backoff_seconds: float | None = Field(default=None, ge=0, le=10)
    enable_fallback: bool | None = None


def get_runtime_config() -> Dict[str, Any]:
    with runtime_lock:
        return dict(runtime_config)


def update_runtime_config(payload: Dict[str, Any]) -> Dict[str, Any]:
    with runtime_lock:
        runtime_config.update(payload)
        snapshot = dict(runtime_config)
    log_event(logger, logging.INFO, "runtime_config_updated", config=snapshot)
    return snapshot


def reset_runtime_config() -> Dict[str, Any]:
    defaults = build_default_config()
    with runtime_lock:
        runtime_config.clear()
        runtime_config.update(defaults)
        snapshot = dict(runtime_config)
    log_event(logger, logging.INFO, "runtime_config_reset", config=snapshot)
    return snapshot


def build_error_response(
    *,
    failure_type: str,
    message: str,
    attempts: int,
    backend_url: str,
    enable_fallback: bool,
) -> JSONResponse:
    status_code = 504 if failure_type == "timeout" else 502
    payload = {
        "status": "error",
        "failure_type": failure_type,
        "message": message,
        "attempts": attempts,
        "backend_url": backend_url,
    }
    if enable_fallback:
        payload = {
            "status": "fallback",
            "failure_type": failure_type,
            "message": message,
            "attempts": attempts,
            "backend_url": backend_url,
            "fallback": {
                "source": "app",
                "reason": "Backend unavailable, synthetic fallback returned for validation scenario.",
            },
        }
        log_event(logger, logging.WARNING, "fallback_returned", payload=payload)
        return JSONResponse(status_code=200, content=payload)

    log_event(logger, logging.ERROR, "proxy_request_failed", payload=payload)
    return JSONResponse(status_code=status_code, content=payload)


def execute_proxy_call() -> JSONResponse:
    config = get_runtime_config()
    backend_url = config["backend_base_url"].rstrip("/")
    timeout_seconds = config["request_timeout_seconds"]
    retry_attempts = config["retry_attempts"]
    retry_backoff_seconds = config["retry_backoff_seconds"]
    enable_fallback = config["enable_fallback"]
    total_attempts = retry_attempts + 1

    last_failure_type = "unknown"
    last_failure_message = "No backend call executed."

    for attempt in range(1, total_attempts + 1):
        start_time = time.perf_counter()
        log_event(
            logger,
            logging.INFO,
            "backend_request_started",
            attempt=attempt,
            total_attempts=total_attempts,
            backend_url=backend_url,
            timeout_seconds=timeout_seconds,
        )

        try:
            with httpx.Client(timeout=timeout_seconds) as client:
                response = client.get(f"{backend_url}/data")
                response.raise_for_status()

            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
            payload = {
                "status": "success",
                "attempts": attempt,
                "retried": attempt > 1,
                "backend_url": backend_url,
                "backend_status_code": response.status_code,
                "duration_ms": duration_ms,
                "backend_response": response.json(),
            }
            log_event(logger, logging.INFO, "backend_request_succeeded", payload=payload)
            return JSONResponse(status_code=200, content=payload)
        except httpx.TimeoutException as exc:
            last_failure_type = "timeout"
            last_failure_message = str(exc) or "Backend request timed out."
            log_event(
                logger,
                logging.WARNING,
                "backend_request_timeout",
                attempt=attempt,
                total_attempts=total_attempts,
                backend_url=backend_url,
                error=last_failure_message,
            )
        except httpx.HTTPStatusError as exc:
            response_text = exc.response.text
            last_failure_type = "http_error"
            last_failure_message = (
                f"Backend returned HTTP {exc.response.status_code}: {response_text}"
            )
            log_event(
                logger,
                logging.WARNING,
                "backend_response_error",
                attempt=attempt,
                total_attempts=total_attempts,
                backend_url=backend_url,
                status_code=exc.response.status_code,
                body=response_text,
            )
            if 400 <= exc.response.status_code < 500:
                break
        except httpx.RequestError as exc:
            last_failure_type = "connect_error"
            last_failure_message = str(exc) or "Backend request could not be completed."
            log_event(
                logger,
                logging.WARNING,
                "backend_request_connect_error",
                attempt=attempt,
                total_attempts=total_attempts,
                backend_url=backend_url,
                error=last_failure_message,
            )

        if attempt < total_attempts:
            time.sleep(retry_backoff_seconds)

    return build_error_response(
        failure_type=last_failure_type,
        message=last_failure_message,
        attempts=total_attempts,
        backend_url=backend_url,
        enable_fallback=enable_fallback,
    )


@app.get("/health")
def health() -> Dict[str, Any]:
    config = get_runtime_config()
    return {
        "status": "ok",
        "service": "app",
        "backend_base_url": config["backend_base_url"],
        "request_timeout_seconds": config["request_timeout_seconds"],
        "retry_attempts": config["retry_attempts"],
    }


@app.get("/proxy-data")
def proxy_data() -> JSONResponse:
    return execute_proxy_call()


@app.get("/admin/runtime-config")
def runtime_config_snapshot() -> Dict[str, Any]:
    return {"status": "ok", "config": get_runtime_config()}


@app.post("/admin/runtime-config")
def set_runtime_config(update: RuntimeConfigUpdate) -> Dict[str, Any]:
    snapshot = update_runtime_config(update.model_dump(exclude_none=True))
    return {"status": "updated", "config": snapshot}


@app.post("/admin/reset")
def reset_runtime() -> Dict[str, Any]:
    snapshot = reset_runtime_config()
    return {"status": "reset", "config": snapshot}

