"""Package the PlatformIO build and optionally publish it to Mokart dev."""

import argparse
import base64
import hashlib
import os
import shutil
import subprocess
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
REMOTE = "https://api-dev.mokart.fr/esp32-ota"
MAX_SLOT = 0x140000


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", type=int)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.version <= 0xFFFFFFFF:
        parser.error("version must be between 1 and 4294967295")

    token = os.getenv("ESP32_OTA_PUBLISH_KEY")
    if args.publish and not token:
        parser.error("set ESP32_OTA_PUBLISH_KEY in your environment")
    key = PROJECT / ".ota" / "signing.pem"
    if not key.is_file():
        parser.error("the local OTA signing key is missing")
    pio = shutil.which("pio") or Path.home() / ".platformio" / "penv" / "bin" / "pio"
    subprocess.run([str(pio), "run", "-d", str(PROJECT)], check=True,
                   env={**os.environ, "PLATFORMIO_BUILD_FLAGS": f"-DMOKART_OTA_VERSION={args.version}"})

    image = (PROJECT / ".pio" / "build" / "esp32dev" / "firmware.bin").read_bytes()
    if len(image) > MAX_SLOT:
        parser.error("firmware exceeds the OTA slot")
    record = f"mokart-esp32-v1 {args.version} {len(image)} {hashlib.sha256(image).hexdigest()}"
    signature = base64.b64encode(subprocess.run(
        ["openssl", "dgst", "-sha256", "-sign", str(key)],
        input=record.encode(), capture_output=True, check=True,
    ).stdout).decode()

    output = PROJECT / ".ota" / str(args.version)
    output.mkdir(parents=True, exist_ok=True)
    (output / f"{args.version}.bin").write_bytes(image)
    (output / "manifest").write_text(f"{record}\n{signature}\n", encoding="ascii")
    print(f"OTA package: {output}")

    if args.publish:
        headers = (
            f"Authorization: Bearer {token}\n"
            "Content-Type: application/octet-stream\n"
            f"X-OTA-Signature: {signature}\n"
        )
        status = subprocess.run([
            "curl", "--silent", "--show-error", "--fail-with-body", "--max-time", "30",
            "--request", "PUT", "--header", "@-", "--data-binary", f"@{output / f'{args.version}.bin'}",
            "--write-out", "%{http_code}", f"{REMOTE}/{args.version}.bin",
        ], input=headers, text=True, capture_output=True)
        if status.returncode != 0 or status.stdout != "204":
            raise SystemExit(f"OTA publication failed: {status.stderr.strip() or status.stdout}")
        print(f"Published firmware {args.version}: HTTP 204")


if __name__ == "__main__":
    main()
