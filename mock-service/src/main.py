import logging
import os
import threading
import time
from typing import Any, Dict

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .logging_utils import configure_logger, log_event


logger = configure_logger("mock-service")
app = FastAPI(title="network-validation-lab mock service", version="1.0.0")
behavior_lock = threading.RLock()


def build_default_behavior() -> Dict[str, Any]:
    return {
        "mode": os.getenv("MOCK_DEFAULT_MODE", "normal"),
        "delay_seconds": float(os.getenv("MOCK_DEFAULT_DELAY_SECONDS", "0")),
        "error_status_code": int(os.getenv("MOCK_DEFAULT_STATUS_CODE", "500")),
        "transient_failures_remaining": 0,
        "payload_version": "2026.03",
    }


behavior_state: Dict[str, Any] = build_default_behavior()


class BehaviorUpdate(BaseModel):
    mode: str | None = Field(default=None, pattern="^(normal|slow|timeout|error|degraded)$")
    delay_seconds: float | None = Field(default=None, ge=0, le=60)
    error_status_code: int | None = Field(default=None, ge=400, le=599)
    transient_failures_remaining: int | None = Field(default=None, ge=0, le=20)
    payload_version: str | None = None


def current_behavior() -> Dict[str, Any]:
    with behavior_lock:
        return dict(behavior_state)


def update_behavior(update: Dict[str, Any]) -> Dict[str, Any]:
    with behavior_lock:
        behavior_state.update(update)
        snapshot = dict(behavior_state)
    log_event(logger, logging.INFO, "behavior_updated", behavior=snapshot)
    return snapshot


def reset_behavior() -> Dict[str, Any]:
    defaults = build_default_behavior()
    with behavior_lock:
        behavior_state.clear()
        behavior_state.update(defaults)
        snapshot = dict(behavior_state)
    log_event(logger, logging.INFO, "behavior_reset", behavior=snapshot)
    return snapshot


def consume_transient_failure() -> bool:
    with behavior_lock:
        remaining = behavior_state["transient_failures_remaining"]
        if remaining <= 0:
            return False
        behavior_state["transient_failures_remaining"] = remaining - 1
        return True


@app.get("/health")
def health() -> Dict[str, Any]:
    return {"status": "ok", "service": "mock-service", "behavior": current_behavior()}


@app.get("/data")
def data() -> JSONResponse:
    behavior = current_behavior()

    if consume_transient_failure():
        log_event(logger, logging.WARNING, "transient_failure_returned", behavior=behavior)
        return JSONResponse(
            status_code=behavior["error_status_code"],
            content={
                "status": "error",
                "source": "mock-service",
                "mode": "transient-error",
                "message": "Injected transient failure for retry validation.",
            },
        )

    if behavior["mode"] in {"slow", "timeout"} and behavior["delay_seconds"] > 0:
        log_event(
            logger,
            logging.INFO,
            "response_delayed",
            mode=behavior["mode"],
            delay_seconds=behavior["delay_seconds"],
        )
        time.sleep(behavior["delay_seconds"])

    if behavior["mode"] == "error":
        log_event(
            logger,
            logging.WARNING,
            "error_response_returned",
            status_code=behavior["error_status_code"],
        )
        return JSONResponse(
            status_code=behavior["error_status_code"],
            content={
                "status": "error",
                "source": "mock-service",
                "mode": "error",
                "message": "Injected backend failure for validation.",
            },
        )

    if behavior["mode"] == "degraded":
        payload = {
            "status": "ok",
            "source": "mock-service",
            "mode": "degraded",
            "degraded": True,
            "cache_age_seconds": 42,
            "payload_version": behavior["payload_version"],
            "data": {
                "network_profile": "edge-home-lab",
                "advisory": "Serving stale data to keep the service available.",
            },
        }
        log_event(logger, logging.INFO, "degraded_response_returned", payload=payload)
        return JSONResponse(status_code=200, content=payload)

    payload = {
        "status": "ok",
        "source": "mock-service",
        "mode": behavior["mode"],
        "payload_version": behavior["payload_version"],
        "degraded": False,
        "data": {
            "network_profile": "edge-home-lab",
            "message": "Healthy response from the controllable backend.",
        },
    }
    log_event(logger, logging.INFO, "healthy_response_returned", payload=payload)
    return JSONResponse(status_code=200, content=payload)


@app.get("/admin/behavior")
def behavior_snapshot() -> Dict[str, Any]:
    return {"status": "ok", "behavior": current_behavior()}


@app.post("/admin/behavior")
def set_behavior(update: BehaviorUpdate) -> Dict[str, Any]:
    snapshot = update_behavior(update.model_dump(exclude_none=True))
    return {"status": "updated", "behavior": snapshot}


@app.post("/admin/reset")
def reset_state() -> Dict[str, Any]:
    snapshot = reset_behavior()
    return {"status": "reset", "behavior": snapshot}

