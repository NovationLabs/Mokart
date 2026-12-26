"""Package the PlatformIO build and optionally publish it to Mokart dev."""

import argparse
import base64
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
REMOTE = "https://api-dev.mokart.fr/esp32-ota"
MAX_SLOT = 0x140000
SECRET_NAMES = ("ESP32_OTA_PUBLISH_KEY", "ESP32_OTA_MOMO_PUBLISH_KEY", "ESP32_OTA_MOMO_SIGNING_PEM")  # gitleaks:allow


def public_der(key: Path) -> bytes:
    return subprocess.run(
        ["openssl", "pkey", "-in", str(key), "-pubout", "-outform", "DER"],
        capture_output=True, check=True, timeout=10,
    ).stdout


def expected_public_der(signer: str) -> bytes:
    header = PROJECT / "src" / ("ota_momo_key.h" if signer == "momo" else "ota_key.h")
    match = re.search(r"-----BEGIN PUBLIC KEY-----.*?-----END PUBLIC KEY-----", header.read_text(), re.S)
    if not match:
        raise ValueError("Signer is not trusted by this firmware")
    return subprocess.run(
        ["openssl", "pkey", "-pubin", "-outform", "DER"],
        input=match.group().encode("ascii") + b"\n", capture_output=True, check=True, timeout=10,
    ).stdout


def publish(version: int, image_path: Path, signature: str, token: str):
    headers = (
        f"Authorization: Bearer {token}\n"
        "Content-Type: application/octet-stream\n"
        f"X-OTA-Signature: {signature}\n"
    )
    result = subprocess.run([
        "curl", "--silent", "--show-error", "--max-time", "45", "--output", os.devnull,
        "--request", "PUT", "--header", "@-", "--data-binary", f"@{image_path}",
        "--write-out", "%{http_code}", f"{REMOTE}/{version}.bin",
    ], input=headers, text=True, capture_output=True)
    if result.returncode != 0 or result.stdout != "204":
        # Do not echo response bodies or subprocess diagnostics possibly containing secrets.
        raise SystemExit(f"OTA publication failed: HTTP {result.stdout if result.stdout.isdigit() else 'unavailable'}")
    print(f"Published firmware {version}: HTTP 204")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", type=int)
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--signer", choices=("owner", "momo"), default="owner")
    args = parser.parse_args()
    if not 1 <= args.version <= 0xFFFFFFFF:
        parser.error("version must be between 1 and 4294967295")

    token_name = "ESP32_OTA_MOMO_PUBLISH_KEY" if args.signer == "momo" else "ESP32_OTA_PUBLISH_KEY"  # gitleaks:allow
    token = os.getenv(token_name, "")
    if args.publish and (not token or "\n" in token or "\r" in token):
        parser.error(f"set {token_name} securely")
    # The worker supplies its key from a sealed environment variable; the owner's
    # legacy key remains a local file. Do not pass either secret to PlatformIO.
    with tempfile.TemporaryDirectory(prefix="mokart-ota-sign-") as directory:
        key = PROJECT / ".ota" / ("momo-signing.pem" if args.signer == "momo" else "signing.pem")
        if args.signer == "momo" and os.getenv("ESP32_OTA_MOMO_SIGNING_PEM"):
            key = Path(directory) / "key.pem"
            fd = os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="ascii") as file:
                file.write(os.environ["ESP32_OTA_MOMO_SIGNING_PEM"])
        if not key.is_file():
            parser.error("OTA signing key is missing")
        try:
            if public_der(key) != expected_public_der(args.signer):
                parser.error("OTA signing key does not match the trusted public key")
        except (ValueError, OSError, subprocess.SubprocessError):
            parser.error("OTA signer verification failed")
        pio = shutil.which("pio") or Path.home() / ".platformio" / "penv" / "bin" / "pio"
        build_env = {name: value for name, value in os.environ.items() if name not in SECRET_NAMES}
        build_env["PLATFORMIO_BUILD_FLAGS"] = f"-DMOKART_OTA_VERSION={args.version}"
        subprocess.run([str(pio), "run", "-d", str(PROJECT)], check=True, env=build_env)

        image = (PROJECT / ".pio" / "build" / "esp32dev" / "firmware.bin").read_bytes()
        if not image or image[0] != 0xE9 or len(image) > MAX_SLOT:
            parser.error("invalid ESP32 firmware or firmware exceeds the OTA slot")
        record = f"mokart-esp32-v1 {args.version} {len(image)} {hashlib.sha256(image).hexdigest()}"
        signed = subprocess.run(
            ["openssl", "dgst", "-sha256", "-sign", str(key)],
            input=record.encode(), capture_output=True, check=True,
        ).stdout
        signature = base64.b64encode(signed).decode()

    output = PROJECT / ".ota" / str(args.version)
    output.mkdir(parents=True, exist_ok=True)
    image_path = output / f"{args.version}.bin"
    image_path.write_bytes(image)
    (output / "manifest").write_text(f"{record}\n{signature}\n", encoding="ascii")
    print(f"OTA package: version {args.version}, {len(image)} bytes, signer {args.signer}")
    if args.publish:
        publish(args.version, image_path, signature, token)


if __name__ == "__main__":
    main()
