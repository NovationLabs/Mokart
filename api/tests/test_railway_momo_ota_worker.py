"""Cover the delegated OTA release worker without network, compiler or publication."""

import io
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError

import pytest

TOOLS = Path(__file__).resolve().parents[2] / "esp32" / "tools"
sys.path.insert(0, str(TOOLS))
import railway_momo_ota as worker  # noqa: E402

COMMIT = "a" * 40
DIGEST = "0" * 64


def manifest(version):
    return f"mokart-esp32-v1 {version} 10 {DIGEST}\nQUJD\n".encode()


def telemetry(version=7, age=timedelta(seconds=30), aware=True):
    received = datetime.now(timezone.utc) - age
    if not aware:
        received = received.replace(tzinfo=None)
    return json.dumps({"sample": {"firmware_version": version,
                                  "received_at": received.isoformat()}}).encode()


class FakeResponse(io.BytesIO):
    def __init__(self, status, data):
        super().__init__(data)
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def fake_network(monkeypatch, responses):
    calls = []

    def urlopen(url, timeout):
        calls.append(url)
        status, data = responses[url]
        return FakeResponse(status, data)

    monkeypatch.setattr(worker, "urlopen", urlopen)
    return calls


def request(version=8, previous=7, minutes=30):
    return json.dumps({
        "version": version, "previous_max": previous, "commit": COMMIT,
        "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat(),
    })


def arm(monkeypatch, raw=None):
    monkeypatch.setenv("MOKART_OTA_REQUEST", raw or request())
    monkeypatch.setenv("RAILWAY_SERVICE_NAME", "mokart-ota-momo")
    monkeypatch.setenv("RAILWAY_GIT_COMMIT_SHA", COMMIT)
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "dev")
    monkeypatch.setenv("ESP32_OTA_MOMO_PUBLISH_KEY", "delegate-token")
    monkeypatch.setenv("ESP32_OTA_MOMO_SIGNING_PEM", "signing-pem")


def test_utc_requires_timezone():
    assert worker.utc("2026-12-26T10:00:00Z").tzinfo is not None
    with pytest.raises(worker.ReleaseRefused, match="UTC timestamp"):
        worker.utc("2026-12-26T10:00:00")


def test_get_rejects_oversized_response(monkeypatch):
    fake_network(monkeypatch, {"u": (200, b"x" * 10)})
    assert worker.get("u", limit=10) == (200, b"x" * 10)
    with pytest.raises(worker.ReleaseRefused, match="response size"):
        worker.get("u", limit=9)


@pytest.mark.parametrize("telemetry_response,manifest_response,reason", [
    ((503, b"{}"), (204, b""), "Telemetry not available"),
    ((200, b'{"sample": {"firmware_version": 0}}'), (204, b""), "Installed version unknown"),
    ((200, b"{}"), (204, b""), "Installed version unknown"),
    ((200, telemetry(age=timedelta(minutes=10))), (204, b""), "Telemetry not recent"),
    ((200, telemetry(age=timedelta(minutes=-5))), (204, b""), "Telemetry not recent"),
    ((200, telemetry(aware=False)), (204, b""), "UTC timestamp required"),
    ((200, telemetry()), (200, b"garbage"), "Unexpected manifest"),
    ((200, telemetry()), (500, b""), "Manifest unavailable"),
])
def test_current_versions_refusals(monkeypatch, telemetry_response, manifest_response, reason):
    fake_network(monkeypatch, {worker.TELEMETRY: telemetry_response,
                               worker.REMOTE + "/manifest": manifest_response})
    with pytest.raises(worker.ReleaseRefused, match=reason):
        worker.current_versions(datetime.now(timezone.utc))


@pytest.mark.parametrize("manifest_response,advertised", [((204, b""), 0), ((200, manifest(6)), 6)])
def test_current_versions_reads_installed_and_advertised(monkeypatch, manifest_response, advertised):
    calls = fake_network(monkeypatch, {worker.TELEMETRY: (200, telemetry(7)),
                                       worker.REMOTE + "/manifest": manifest_response})
    assert worker.current_versions(datetime.now(timezone.utc)) == (7, advertised)
    assert calls == [worker.TELEMETRY, worker.REMOTE + "/manifest"]


def test_check_floor(monkeypatch, capsys):
    fake_network(monkeypatch, {worker.TELEMETRY: (200, telemetry(7)),
                               worker.REMOTE + "/manifest": (200, manifest(6))})
    now = datetime.now(timezone.utc)
    with pytest.raises(worker.ReleaseRefused, match="expired"):
        worker.check_floor(8, 7, now - timedelta(seconds=1))
    with pytest.raises(worker.ReleaseRefused, match="exceed all known versions"):
        worker.check_floor(7, 5, now + timedelta(minutes=10))
    worker.check_floor(8, 7, now + timedelta(minutes=10))
    assert "installed=7, announced=6, historical_floor=7, target=8" in capsys.readouterr().out


def test_main_publishes_after_two_preflights(monkeypatch, tmp_path):
    arm(monkeypatch)
    fake_network(monkeypatch, {worker.TELEMETRY: (200, telemetry(7)),
                               worker.REMOTE + "/manifest": (204, b"")})
    output = tmp_path / ".ota" / "8"
    output.mkdir(parents=True)
    (output / "manifest").write_text(manifest(8).decode(), encoding="ascii")
    (output / "8.bin").write_bytes(b"\xe9image")
    monkeypatch.setattr(worker, "PROJECT", tmp_path)
    builds, publications = [], []
    monkeypatch.setattr(worker.subprocess, "run", lambda cmd, check: builds.append(cmd))
    monkeypatch.setattr(worker, "publish", lambda *args: publications.append(args))

    worker.main()

    assert builds == [[sys.executable, str(TOOLS / "package_ota.py"), "8", "--signer", "momo"]]
    assert publications == [(8, output / "8.bin", "QUJD", "delegate-token")]


@pytest.mark.parametrize("name,value,reason", [
    ("ESP32_OTA_MOMO_PUBLISH_KEY", "", "Delegate secrets missing"),
    ("ESP32_OTA_MOMO_PUBLISH_KEY", "bad\ntoken", "Delegate secrets missing"),
    ("ESP32_OTA_MOMO_SIGNING_PEM", "", "Delegate secrets missing"),
    ("RAILWAY_ENVIRONMENT_NAME", "production", "Expected Mokart Railway dev"),
])
def test_main_refuses_before_network(monkeypatch, name, value, reason):
    arm(monkeypatch)
    monkeypatch.setenv(name, value)
    monkeypatch.setattr(worker, "urlopen", lambda *a, **k: pytest.fail("network used"))
    with pytest.raises(SystemExit, match=reason):
        worker.main()


def test_main_hides_unexpected_failures(monkeypatch):
    arm(monkeypatch)

    def broken(url, timeout):
        raise HTTPError(url, 500, "secret-bearing failure", {}, None)

    monkeypatch.setattr(worker, "urlopen", broken)
    with pytest.raises(SystemExit) as exc:
        worker.main()
    assert "HTTPError" in str(exc.value) and "secret-bearing" not in str(exc.value)

    arm(monkeypatch)
    fake_network(monkeypatch, {worker.TELEMETRY: (200, telemetry(7)),
                               worker.REMOTE + "/manifest": (204, b"")})

    def fail_build(cmd, check):
        raise subprocess.CalledProcessError(1, cmd)

    monkeypatch.setattr(worker.subprocess, "run", fail_build)
    with pytest.raises(SystemExit, match="CalledProcessError"):
        worker.main()
