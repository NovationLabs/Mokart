import base64
import hashlib
import subprocess
import sys
from pathlib import Path
from subprocess import CompletedProcess

import pytest

from esp32.tools import package_ota
from HELP.cli_paths import data_path as helper_path
from HELP.wkt_to_gpsvisualizer import load_wkt_lonlat, write_gpsvis
from security.grc.mokart_grc import report_path

RPI_DIR = Path(__file__).resolve().parents[2] / ".rpi"


def load_rpi(name):
    """Load an archived Raspberry Pi script; the .rpi folder is not a valid package name."""
    import importlib.util

    if str(RPI_DIR) not in sys.path:
        sys.path.insert(0, str(RPI_DIR))
    spec = importlib.util.spec_from_file_location(f"mokart_rpi_{name}", RPI_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


data_path = load_rpi("cli_paths").data_path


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


def make_signing_fixture(project, signer="owner"):
    stem = "momo-" if signer == "momo" else ""
    key = project / ".ota" / f"{stem}signing.pem"
    key.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", str(key)],
        check=True, capture_output=True,
    )
    public = subprocess.run(
        ["openssl", "pkey", "-in", str(key), "-pubout"], capture_output=True, check=True,
    ).stdout
    header = project / "src" / f"ota_{stem.replace('-', '_')}key.h"
    header.parent.mkdir(parents=True, exist_ok=True)
    header.write_bytes(b'R"KEY(' + public + b')KEY";\n')
    return key, public


@pytest.mark.parametrize("signer", ["owner", "momo"])
@pytest.mark.parametrize("publish, status", [(False, None), (True, "204"), (True, "409")])
def test_package_ota(tmp_path, monkeypatch, signer, publish, status, capsys):
    monkeypatch.setattr(package_ota, "PROJECT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["package_ota", "42", "--signer", signer] + (["--publish"] if publish else []))
    monkeypatch.setenv("ESP32_OTA_PUBLISH_KEY", "owner-fixture")
    monkeypatch.setenv("ESP32_OTA_MOMO_PUBLISH_KEY", "delegate-fixture")
    key, public = make_signing_fixture(tmp_path, signer)
    monkeypatch.setenv("ESP32_OTA_MOMO_SIGNING_PEM", key.read_text())
    image = b"\xe9firmware"
    record = f"mokart-esp32-v1 42 {len(image)} {hashlib.sha256(image).hexdigest()}"
    commands = []
    original_run = subprocess.run
    monkeypatch.setattr(package_ota.shutil, "which", lambda _: "pio")
    output = tmp_path / ".ota/42"
    signature = None

    def run(command, **kwargs):
        nonlocal signature
        commands.append(command[0])
        if command[0] == "openssl":
            if command[1] == "dgst":
                assert kwargs["input"] == record.encode()
            return original_run(command, **kwargs)
        if command[0] == "curl":
            assert command[-1] == f"{package_ota.REMOTE}/42.bin"
            assert command[command.index("--header") + 1] == "@-"
            assert command[command.index("--request") + 1] == "PUT"
            assert command[command.index("--data-binary") + 1] == f"@{output / '42.bin'}"
            token = "delegate-fixture" if signer == "momo" else "owner-fixture"
            assert all(token not in arg for arg in command)
            signature = (output / "manifest").read_text().splitlines()[1]
            assert kwargs["input"] == (
                f"Authorization: Bearer {token}\n"
                "Content-Type: application/octet-stream\n"
                f"X-OTA-Signature: {signature}\n"
            )
            assert kwargs["text"] is True
            return CompletedProcess(command, 0, stdout=status, stderr="fixture private diagnostic")
        assert command == ["pio", "run", "-d", str(tmp_path)]
        assert kwargs["env"]["PLATFORMIO_BUILD_FLAGS"] == "-DMOKART_OTA_VERSION=42"
        assert all(name not in kwargs["env"] for name in package_ota.SECRET_NAMES)
        firmware = tmp_path / ".pio/build/esp32dev/firmware.bin"
        firmware.parent.mkdir(parents=True)
        firmware.write_bytes(image)
        return CompletedProcess(command, 0)

    monkeypatch.setattr(package_ota.subprocess, "run", run)
    if status == "409":
        with pytest.raises(SystemExit, match="409") as exc:
            package_ota.main()
        assert str(exc.value) == "OTA publication failed: HTTP 409"
    else:
        package_ota.main()
    assert (output / "42.bin").read_bytes() == image
    manifest_record, manifest_signature = (output / "manifest").read_text().splitlines()
    assert manifest_record == record
    if publish:
        assert manifest_signature == signature
    signature_file = tmp_path / "signature.der"
    signature_file.write_bytes(base64.b64decode(manifest_signature, validate=True))
    public_file = tmp_path / "public.pem"
    public_file.write_bytes(public)
    verified = original_run(
        ["openssl", "dgst", "-sha256", "-verify", str(public_file), "-signature", str(signature_file)],
        input=record.encode(), check=True, capture_output=True,
    )
    assert verified.returncode == 0
    assert commands.count("pio") == 1
    assert commands.count("curl") == int(publish)
    diagnostics = capsys.readouterr()
    assert "fixture private diagnostic" not in diagnostics.out + diagnostics.err
    assert "owner-fixture" not in diagnostics.out + diagnostics.err
    assert "delegate-fixture" not in diagnostics.out + diagnostics.err


def test_package_ota_rejects_untrusted_signing_key(tmp_path, monkeypatch):
    monkeypatch.setattr(package_ota, "PROJECT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["package_ota", "42"])
    key, _ = make_signing_fixture(tmp_path)
    # Replace only the signing key, leaving the embedded trust anchor unchanged.
    subprocess.run(
        ["openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", str(key)],
        check=True, capture_output=True,
    )
    original_run = subprocess.run

    def run(command, **kwargs):
        assert command[0] == "openssl" and command[1] == "pkey"
        return original_run(command, **kwargs)

    monkeypatch.setattr(package_ota.subprocess, "run", run)
    with pytest.raises(SystemExit) as exc:
        package_ota.main()
    assert exc.value.code == 2
    assert not (tmp_path / ".ota/42").exists()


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

    build_circuit, ingest_session = load_rpi("build_circuit"), load_rpi("ingest_session")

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


def test_historical_circuit_path(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    assert helper_path(tmp_path / "circuit_in_1.csv") == tmp_path / "circuit_in_1.csv"
    with pytest.raises(ValueError):
        helper_path(tmp_path / "other.csv")


def test_circuit_rejects_directory_globs(monkeypatch):
    build_circuit = load_rpi("build_circuit")

    monkeypatch.setattr(sys, "argv", ["build_circuit", "track*/input.csv"])
    with pytest.raises(ValueError, match="Wildcards"):
        build_circuit.main()



def test_circuit_expands_filename_globs(tmp_path, monkeypatch):
    import math

    build_circuit = load_rpi("build_circuit")
    monkeypatch.chdir(tmp_path)
    with Path("gnss_1.csv").open("w") as stream:
        stream.write("lat,lon,speed_kmh\n")
        for i in range(1200):
            angle = i * math.tau / 300
            stream.write(f"{48 + math.sin(angle) / 1000},{2 + math.cos(angle) / 1000},40\n")
    for pattern in ("gnss_*", "gnss_*.c[sv][sv]"):
        Path("circuit_reconstructed.csv").unlink(missing_ok=True)
        monkeypatch.setattr(sys, "argv", ["build_circuit", pattern])
        build_circuit.main()
        assert "# trajectoire" in Path("circuit_reconstructed.csv").read_text()


def test_circuit_allows_glob_characters_in_working_directory(tmp_path, monkeypatch):
    import math

    build_circuit = load_rpi("build_circuit")
    work = tmp_path / "track[1]"
    work.mkdir()
    monkeypatch.chdir(work)
    with Path("gnss_1.csv").open("w") as stream:
        stream.write("lat,lon,speed_kmh\n")
        for i in range(1200):
            angle = i * math.tau / 300
            stream.write(f"{48 + math.sin(angle) / 1000},{2 + math.cos(angle) / 1000},40\n")
    monkeypatch.setattr(sys, "argv", ["build_circuit", "gnss_1.csv"])
    build_circuit.main()
    assert "# trajectoire" in Path("circuit_reconstructed.csv").read_text()


@pytest.mark.parametrize("module", ["build_circuit", "ingest_session", "visualize_gnss_circuit_2d"])
def test_standalone_csv_validation(module, monkeypatch):
    import runpy

    folder = Path(__file__).resolve().parents[2] / ("HELP" if module.startswith("visualize") else ".rpi")
    monkeypatch.syspath_prepend(str(folder))
    monkeypatch.delitem(sys.modules, "cli_paths", raising=False)
    monkeypatch.setitem(sys.modules, "pygame", object())
    script = runpy.run_path(str(folder / f"{module}.py"))
    with pytest.raises(ValueError, match="Expected a .csv file"):
        script["data_path"]("track.txt")


@pytest.mark.parametrize("script", ["point_editor", "wkt_to_gpsvisualizer"])
def test_missing_cli_input(script, tmp_path, monkeypatch, capsys):
    import runpy

    folder = Path(__file__).resolve().parents[2] / "HELP"
    monkeypatch.chdir(tmp_path)
    monkeypatch.syspath_prepend(str(folder))
    monkeypatch.delitem(sys.modules, "cli_paths", raising=False)
    monkeypatch.setitem(sys.modules, "tkinter", object())
    monkeypatch.setattr(sys, "argv", [script, "missing.csv"])
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(folder / f"{script}.py"), run_name="__main__")
    assert "Fichier introuvable: missing.csv" in capsys.readouterr().out + str(exc.value)


def test_gui_csv_inputs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setitem(sys.modules, "pygame", object())
    monkeypatch.setitem(sys.modules, "tkinter", object())
    from HELP import point_editor, visualize_gnss_circuit_2d

    Path("track.csv").write_text("lat,lon\n48,2\nbad,3\n")
    assert visualize_gnss_circuit_2d.load_gnss("track.csv") == [(2, 48)]
    assert point_editor.data_path("track.csv") == tmp_path / "track.csv"
    with pytest.raises(ValueError, match="Expected a .csv file"):
        data_path("track.txt")
