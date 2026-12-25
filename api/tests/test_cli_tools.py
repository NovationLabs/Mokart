import base64
import hashlib
import sys
from pathlib import Path
from subprocess import CompletedProcess

import pytest

from esp32.tools import package_ota
from HELP.cli_paths import data_path as helper_path
from HELP.wkt_to_gpsvisualizer import load_wkt_lonlat, write_gpsvis
from rpi.cli_paths import data_path
from security.grc.mokart_grc import report_path


@pytest.mark.parametrize("validate", [data_path, helper_path, report_path])
def test_file_boundary(tmp_path, monkeypatch, validate):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    assert validate("input.csv") == work / "input.csv"
    (work / "link").symlink_to(tmp_path, target_is_directory=True)
    for name in ("../outside.csv", "link/outside.csv", tmp_path / "outside.csv"):
        with pytest.raises(ValueError):
            validate(name)


def test_runner_reports(tmp_path, monkeypatch):
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    report = tmp_path / "outils" / "score.md"
    assert report_path(report, (".md",), output=True) == report
    with pytest.raises(ValueError):
        report_path(report, (".md",))
    with pytest.raises(ValueError):
        report_path(report, (".json",), output=True)


def test_convert_circuit(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("track.csv").write_text("geometry\nPOLYGON ((2.5 48.5))\n")
    points = load_wkt_lonlat("track.csv")
    write_gpsvis("out/gps.csv", points)
    assert Path("out/gps.csv").read_text().splitlines() == ["latitude,longitude", "48.5,2.5"]
    with pytest.raises(ValueError):
        write_gpsvis("other/file.py", points)
    assert not Path("other").exists()


@pytest.mark.parametrize("publish, status", [(False, None), (True, "204"), (True, "409")])
def test_package_ota(tmp_path, monkeypatch, publish, status):
    monkeypatch.setattr(package_ota, "PROJECT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["package_ota", "42"] + (["--publish"] if publish else []))
    monkeypatch.setenv("ESP32_OTA_PUBLISH_KEY", "fixture")
    (tmp_path / ".ota").mkdir()
    (tmp_path / ".ota/signing.pem").touch()
    image = b"\xe9firmware"
    record = f"mokart-esp32-v1 42 {len(image)} {hashlib.sha256(image).hexdigest()}"
    commands = []

    def run(command, **kwargs):
        commands.append(command[0])
        if command[0] == "openssl":
            assert kwargs["input"] == record.encode()
            return CompletedProcess(command, 0, stdout=b"signature")
        if command[0] == "curl":
            assert command[-1].endswith("/42.bin")
            return CompletedProcess(command, 0, stdout=status, stderr="")
        assert kwargs["env"]["PLATFORMIO_BUILD_FLAGS"] == "-DMOKART_OTA_VERSION=42"
        firmware = tmp_path / ".pio/build/esp32dev/firmware.bin"
        firmware.parent.mkdir(parents=True)
        firmware.write_bytes(image)
        return CompletedProcess(command, 0)

    monkeypatch.setattr(package_ota.subprocess, "run", run)
    if status == "409":
        with pytest.raises(SystemExit, match="409"):
            package_ota.main()
        return
    package_ota.main()
    output = tmp_path / ".ota/42"
    assert (output / "42.bin").read_bytes() == image
    signature = base64.b64encode(b"signature").decode()
    assert (output / "manifest").read_text() == f"{record}\n{signature}\n"
    assert ("curl" in commands) == publish


@pytest.mark.parametrize("version", ["0", "4294967296"])
def test_invalid_ota_version(monkeypatch, version):
    monkeypatch.setattr(sys, "argv", ["package_ota", version])
    with pytest.raises(SystemExit) as exc:
        package_ota.main()
    assert exc.value.code == 2


def test_missing_ota_credentials(tmp_path, monkeypatch):
    monkeypatch.setattr(package_ota, "PROJECT", tmp_path)
    monkeypatch.delenv("ESP32_OTA_PUBLISH_KEY", raising=False)
    for flags in (["--publish"], []):
        monkeypatch.setattr(sys, "argv", ["package_ota", "1", *flags])
        with pytest.raises(SystemExit) as exc:
            package_ota.main()
        assert exc.value.code == 2


def test_grc_reports_for_empty_project(tmp_path, monkeypatch):
    from security.grc.mokart_grc import main

    monkeypatch.chdir(tmp_path)
    assert main(["--racine", ".", "--format", "markdown", "--sortie", "report.md"]) == 0
    assert Path("report.md").read_text().strip()


def test_reconstruct_and_ingest_telemetry(tmp_path, monkeypatch):
    import math

    from rpi import build_circuit, ingest_session

    monkeypatch.chdir(tmp_path)
    with Path("gnss_1.csv").open("w") as stream:
        stream.write("lat,lon,speed_kmh\n")
        for i in range(1200):
            angle = i * math.tau / 300
            stream.write(f"{48 + math.sin(angle) / 1000},{2 + math.cos(angle) / 1000},40\n")
    monkeypatch.setattr(sys, "argv", ["build_circuit", "gnss_*.csv"])
    build_circuit.main()
    assert "# trajectoire" in Path("circuit_reconstructed.csv").read_text()
    assert "<svg" in Path("circuit_reconstructed.svg").read_text()
    assert len(ingest_session.load_gnss("gnss_1.csv")) == 1200
    Path("imu.csv").write_text("heure,ax\n00:00:02.5,0.2\n")
    assert ingest_session.load_imu("imu.csv")[0]["ax"] == 0.2
