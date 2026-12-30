import os
import secrets
from datetime import datetime, timezone
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import AwareDatetime, BaseModel, Field, FiniteFloat, field_validator

router = APIRouter(tags=["ESP32"])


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
    firmware_version: int | None = Field(default=None, ge=1, le=4294967295)
    hostname: str | None = Field(default=None, min_length=1, max_length=63, pattern=r"^[a-zA-Z0-9_.-]+$")
    local_ip: IPv4Address | None = None
    oled_connected: bool | None = None
    # Exactly 1024 bytes of SSD1306 page data, lowercase hex. Legacy clients omit it.
    oled_frame: str | None = Field(default=None, min_length=2048, max_length=2048, pattern=r"^[0-9a-f]{2048}$")


    @field_validator("local_ip")
    @classmethod
    def non_public_local_ip(cls, value: IPv4Address | None) -> IPv4Address | None:
        # The monitor is publicly readable: never expose a global interface IP.
        allowed = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16", "100.64.0.0/10")
        return value if value is not None and any(value in IPv4Network(net) for net in allowed) else None


@router.get("/esp32", response_class=HTMLResponse, dependencies=[Depends(enabled_key)])
async def page():
    return Path(__file__).with_name("index.html").read_text(encoding="utf-8")


@router.get("/esp32-test", response_class=RedirectResponse, dependencies=[Depends(enabled_key)], include_in_schema=False)
async def legacy_page():
    return RedirectResponse("/esp32", status_code=307)


@router.post("/esp32-test/data", dependencies=[Depends(require_key)], include_in_schema=False)
@router.post("/esp32/data", dependencies=[Depends(require_key)])
async def receive(sample: Telemetry, request: Request):
    request.app.state.esp32_sample = {
        **sample.model_dump(mode="json"),
        "received_at": datetime.now(timezone.utc).isoformat(),
    }
    return {"status": "ok"}


@router.get("/esp32-test/data", dependencies=[Depends(enabled_key)], include_in_schema=False)
@router.get("/esp32/data", dependencies=[Depends(enabled_key)])
async def latest(request: Request):
    return {"sample": getattr(request.app.state, "esp32_sample", None)}
