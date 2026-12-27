import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from railway_momo_ota import release_request

NOW = datetime(2026, 12, 26, tzinfo=timezone.utc)
COMMIT = "a" * 40


def request(**changes):
    return json.dumps({
        "version": 8, "previous_max": 7, "commit": COMMIT,
        "expires_at": (NOW + timedelta(minutes=30)).isoformat(), **changes,
    })


def test_valid_request():
    assert release_request(request(), COMMIT, "dev", NOW)[:2] == (8, 7)


@pytest.mark.parametrize("raw,commit,environment", [
    (request(), COMMIT, "production"),
    (request(), "b" * 40, "dev"),
    (request(version=7), COMMIT, "dev"),
    (request(version=True), COMMIT, "dev"),
    (request(previous_max=0), COMMIT, "dev"),
    (request(expires_at=NOW.isoformat()), COMMIT, "dev"),
    (request(expires_at=(NOW + timedelta(hours=2)).isoformat()), COMMIT, "dev"),
    (request(extra="unexpected"), COMMIT, "dev"),
])
def test_refuse_unapproved_request(raw, commit, environment):
    with pytest.raises(ValueError):
        release_request(raw, commit, environment, NOW)


def test_provisioning_and_key_match(tmp_path, monkeypatch):
    import os
    import stat
    import provision_momo_ota as provision
    import package_ota

    project = tmp_path / "esp32"
    private = project / ".ota" / "momo-signing.pem"
    public = project / ".ota" / "momo-public.pem"
    token = project / ".ota" / "momo-publish-token"
    header = project / "src" / "ota_momo_key.h"
    header.parent.mkdir(parents=True)
    monkeypatch.setattr(provision, "PRIVATE", private)
    monkeypatch.setattr(provision, "PUBLIC", public)
    monkeypatch.setattr(provision, "TOKEN", token)
    monkeypatch.setattr(provision, "HEADER", header)
    monkeypatch.setattr(package_ota, "PROJECT", project)
    previous_umask = os.umask(0o077)
    try:
        provision.main()
    finally:
        os.umask(previous_umask)
    assert package_ota.public_der(private) == package_ota.expected_public_der("momo")
    assert stat.S_IMODE(private.stat().st_mode) == 0o600
    assert stat.S_IMODE(token.stat().st_mode) == 0o600
    assert len(token.read_text().strip()) == 64
    assert "PRIVATE KEY" not in header.read_text()
    assert token.read_text().strip() not in header.read_text()
    original = private.read_bytes()
    with pytest.raises(SystemExit):
        provision.main()
    assert private.read_bytes() == original


def test_unarmed_and_wrong_service_do_not_publish(monkeypatch, capsys):
    import railway_momo_ota

    monkeypatch.delenv("MOKART_OTA_REQUEST", raising=False)
    railway_momo_ota.main()
    assert "unarmed" in capsys.readouterr().out
    monkeypatch.setenv("MOKART_OTA_REQUEST", request())
    monkeypatch.setenv("RAILWAY_SERVICE_NAME", "api")
    monkeypatch.setenv("RAILWAY_GIT_COMMIT_SHA", COMMIT)
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "dev")
    monkeypatch.setenv("ESP32_OTA_MOMO_PUBLISH_KEY", "test-publish-key")
    monkeypatch.setenv("ESP32_OTA_MOMO_SIGNING_PEM", "test-signing-pem")
    with pytest.raises(SystemExit, match="Expected dedicated OTA service"):
        railway_momo_ota.main()
