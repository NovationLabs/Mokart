"""Generate the delegated OTA key/token on the owner's Mac; never print secrets."""

import os
import secrets
import subprocess
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
PRIVATE = PROJECT / ".ota" / "momo-signing.pem"
PUBLIC = PROJECT / ".ota" / "momo-public.pem"
TOKEN = PROJECT / ".ota" / "momo-publish-token"
HEADER = PROJECT / "src" / "ota_momo_key.h"


def main():
    os.umask(0o077)
    PRIVATE.parent.mkdir(mode=0o700, exist_ok=True)
    if PRIVATE.exists() or TOKEN.exists():
        raise SystemExit("Existing Momo credentials detected. Stop to avoid rotating them accidentally.")
    # Reserve the path with mode 0600; openssl writes the key, not stdout.
    with PRIVATE.open("xb") as key:
        subprocess.run(
            ["openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout"],
            stdout=key, check=True, stderr=subprocess.PIPE,
        )
    public = subprocess.run(
        ["openssl", "pkey", "-in", str(PRIVATE), "-pubout"],
        capture_output=True, check=True,
    ).stdout.decode("ascii")
    PUBLIC.write_text(public, encoding="ascii")
    with TOKEN.open("x", encoding="ascii") as file:
        file.write(secrets.token_hex(32) + "\n")
    HEADER.write_text(
        '#pragma once\n// Momo delegated OTA public key (not a secret).\n'
        'constexpr char OTA_MOMO_PUBLIC_KEY[] = R"PEM(' + public + ')PEM";\n',
        encoding="ascii",
    )
    print("Created Momo credentials under esp32/.ota and public header in esp32/src.")
    print("Commit ONLY esp32/src/ota_momo_key.h. Keep .ota ignored and do not share secrets in chat.")


if __name__ == "__main__":
    main()
