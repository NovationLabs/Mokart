"""Explicit, short-lived Mokart dev OTA release job; never publishes on an unarmed deploy."""

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

from package_ota import PROJECT, REMOTE, publish

TELEMETRY = "https://api-dev.mokart.fr/esp32-test/data"


class ReleaseRefused(ValueError):
    """A fixed, non-sensitive refusal reason suitable for release logs."""


def utc(value):
    value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ReleaseRefused("UTC timestamp required")
    return value.astimezone(timezone.utc)


def release_request(raw, commit, environment, now):
    if environment != "dev" or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ReleaseRefused("Expected Mokart Railway dev and an exact source commit")
    request = json.loads(raw)
    if set(request) != {"version", "previous_max", "commit", "expires_at"}:
        raise ReleaseRefused("Invalid OTA request fields")
    version, previous = request["version"], request["previous_max"]
    if type(version) is not int or type(previous) is not int or not 0 < previous < version <= 0xFFFFFFFF:
        raise ReleaseRefused("Invalid OTA version floor")
    if request["commit"] != commit:
        raise ReleaseRefused("Source commit not approved")
    expiry = utc(request["expires_at"])
    if not now < expiry <= now + timedelta(minutes=45):
        raise ReleaseRefused("Expired or excessively long release window")
    return version, previous, expiry


def get(url, limit=65536):
    with urlopen(url, timeout=15) as response:
        data = response.read(limit + 1)
        if len(data) > limit:
            raise ReleaseRefused("Unexpected response size")
        return response.status, data


def current_versions(now):
    status, raw = get(TELEMETRY)
    if status != 200:
        raise ReleaseRefused("Telemetry not available")
    sample = json.loads(raw).get("sample") or {}
    installed = sample.get("firmware_version")
    if type(installed) is not int or installed < 1:
        raise ReleaseRefused("Installed version unknown")
    age = now - utc(sample["received_at"])
    if age < -timedelta(seconds=10) or age > timedelta(minutes=5):
        raise ReleaseRefused("Telemetry not recent")
    status, raw = get(REMOTE + "/manifest", limit=256)
    if status == 204:
        advertised = 0
    elif status == 200:
        match = re.fullmatch(rb"mokart-esp32-v1 ([0-9]+) [0-9]+ [0-9a-f]{64}\n[A-Za-z0-9+/=]+\n", raw)
        if not match:
            raise ReleaseRefused("Unexpected manifest")
        advertised = int(match.group(1))
    else:
        raise ReleaseRefused("Manifest unavailable")
    return installed, advertised


def check_floor(version, previous, expiry):
    now = datetime.now(timezone.utc)
    if now >= expiry:
        raise ReleaseRefused("Release window expired")
    installed, advertised = current_versions(now)
    if version <= max(previous, installed, advertised):
        raise ReleaseRefused("Release version must exceed all known versions")
    print(f"Preflight: installed={installed}, announced={advertised}, historical_floor={previous}, target={version}")


def main():
    raw = os.getenv("MOKART_OTA_REQUEST", "")
    if not raw:
        print("OTA job unarmed; no action")
        return
    try:
        if os.getenv("RAILWAY_SERVICE_NAME") != "mokart-ota-momo":
            raise ReleaseRefused("Expected dedicated OTA service")
        version, previous, expiry = release_request(
            raw, os.getenv("RAILWAY_GIT_COMMIT_SHA", ""),
            os.getenv("RAILWAY_ENVIRONMENT_NAME", ""), datetime.now(timezone.utc),
        )
        token = os.environ["ESP32_OTA_MOMO_PUBLISH_KEY"]
        if not token or "\n" in token or "\r" in token or not os.getenv("ESP32_OTA_MOMO_SIGNING_PEM"):
            raise ReleaseRefused("Delegate secrets missing")
        check_floor(version, previous, expiry)
        # No publication in the compiler/signing subprocess.
        subprocess.run([sys.executable, str(Path(__file__).with_name("package_ota.py")),
                        str(version), "--signer", "momo"], check=True)
        check_floor(version, previous, expiry)
        output = PROJECT / ".ota" / str(version)
        signature = (output / "manifest").read_text(encoding="ascii").splitlines()[1]
        if datetime.now(timezone.utc) >= expiry:
            raise ReleaseRefused("Release window expired")
        publish(version, output / f"{version}.bin", signature, token)
    except ReleaseRefused as exc:
        raise SystemExit(f"OTA job refused: {exc}") from None
    except (ValueError, KeyError, TypeError, OSError, HTTPError, subprocess.SubprocessError) as exc:
        # Never echo request data, HTTP response bodies or secret-bearing subprocess diagnostics.
        raise SystemExit(f"OTA job refused: {type(exc).__name__}; check preflight and source version") from None


if __name__ == "__main__":
    main()
