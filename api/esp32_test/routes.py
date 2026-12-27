import os
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import AwareDatetime, BaseModel, Field, FiniteFloat

router = APIRouter(prefix="/esp32-test", tags=["ESP32 test"])


def enabled_key() -> str:
    key = os.getenv("ESP32_TEST_KEY")
    if not key:
        raise HTTPException(status_code=404, detail="Not found")
    return key


def require_key(
    key: Annotated[str, Depends(enabled_key)],
    authorization: Annotated[str | None, Header()] = None,
):
    expected = f"Bearer {key}"
    if not secrets.compare_digest((authorization or "").encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Invalid access key")


class ImuSample(BaseModel):
    ax_g: FiniteFloat
    ay_g: FiniteFloat
    az_g: FiniteFloat
    gx_dps: FiniteFloat
    gy_dps: FiniteFloat
    gz_dps: FiniteFloat
    temperature_c: FiniteFloat


class Telemetry(BaseModel):
    device_time: AwareDatetime
    rssi_dbm: int = Field(ge=-127, le=0)
    uptime_s: int = Field(ge=0)
    imu: ImuSample | None = None
    firmware_version: int | None = Field(default=None, ge=1)


@router.get("", response_class=HTMLResponse, dependencies=[Depends(enabled_key)])
async def page():
    return Path(__file__).with_name("index.html").read_text(encoding="utf-8")


@router.post("/data", dependencies=[Depends(require_key)])
async def receive(sample: Telemetry, request: Request):
    request.app.state.esp32_sample = {
        **sample.model_dump(mode="json"),
        "received_at": datetime.now(timezone.utc).isoformat(),
    }
    return {"status": "ok"}


@router.get("/data", dependencies=[Depends(enabled_key)])
async def latest(request: Request):
    return {"sample": getattr(request.app.state, "esp32_sample", None)}
