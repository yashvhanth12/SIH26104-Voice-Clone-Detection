"""Same-origin M4 gateway: M3 analysis followed by M5 action selection."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse

from m3_service.schemas import AudioRequest, RiskResponse
from m5_service.security import SecurityDecision, decide_action


class M3GatewayError(RuntimeError):
    """M3 unavailable or returned a malformed analysis."""


def _m3_result(
    request: AudioRequest,
    *,
    base_url: str,
    timeout: float,
) -> RiskResponse:
    try:
        response = httpx.post(
            f"{base_url.rstrip('/')}/analyze",
            json=request.model_dump(),
            timeout=timeout,
        )
    except httpx.TimeoutException as exc:
        raise M3GatewayError("M3 analysis timed out") from exc
    except httpx.HTTPError as exc:
        raise M3GatewayError(f"unable to reach M3: {exc}") from exc
    if response.status_code != 200:
        raise M3GatewayError(f"M3 returned HTTP {response.status_code}")
    try:
        result = RiskResponse.model_validate(response.json())
    except ValueError as exc:
        raise M3GatewayError(f"M3 returned a malformed response: {exc}") from exc
    if result.chunk_id != request.chunk_id or result.language != request.language:
        raise M3GatewayError("M3 response identity does not match the request")
    return result


def _security_payload(decision: SecurityDecision) -> dict[str, Any]:
    return {
        "action": decision.action.value,
        "message": decision.message,
        "sensitive_action_allowed": decision.sensitive_action_allowed,
        "retention": decision.retention,
    }


def create_app() -> FastAPI:
    app = FastAPI(title="SIH26104 M4 Security Gateway", version="1.0")
    static_root = Path(__file__).parents[2] / "m4_frontend"

    @app.get("/")
    def frontend() -> FileResponse:
        return FileResponse(static_root / "index.html")

    @app.get("/styles.css")
    def styles() -> FileResponse:
        return FileResponse(static_root / "styles.css", media_type="text/css")

    @app.get("/app.js")
    def script() -> FileResponse:
        return FileResponse(static_root / "app.js", media_type="application/javascript")

    @app.post("/analyze")
    def analyze(
        request: AudioRequest,
        x_api_key: str | None = Header(default=None),
    ) -> dict[str, Any]:
        expected_key = os.getenv("M4_API_KEY")
        if expected_key and x_api_key != expected_key:
            raise HTTPException(status_code=401, detail="authentication required")
        try:
            result = _m3_result(
                request,
                base_url=os.getenv("M3_BASE_URL", "http://127.0.0.1:8001"),
                timeout=float(os.getenv("M3_TIMEOUT_SECONDS", "5.0")),
            )
            decision = decide_action(result)
        except M3GatewayError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        except (ValueError, PermissionError) as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        return {
            **result.model_dump(mode="json"),
            "analysis_status": "complete",
            "security": _security_payload(decision),
        }

    return app


app = create_app()
