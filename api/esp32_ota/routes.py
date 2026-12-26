import base64
import hashlib
import os
import secrets
import subprocess
import tempfile
from pathlib import Path

from fastapi import APIRouter, Header, HTTPException, Request, Response

router = APIRouter(prefix="/esp32-ota", tags=["ESP32 OTA"])
MAX_IMAGE_SIZE = 0x140000


def publish_key() -> str:
    key = os.getenv("ESP32_OTA_PUBLISH_KEY")
    if not key:
        raise HTTPException(status_code=404)
    return key


def publisher_role(authorization: str) -> str:
    owner_token = publish_key()
    momo_enabled = (os.getenv("RAILWAY_ENVIRONMENT_NAME") == "dev" and
                    os.getenv("ESP32_OTA_MOMO_ENABLED") == "1")
    momo_token = os.getenv("ESP32_OTA_MOMO_PUBLISH_KEY", "") if momo_enabled else ""
    if momo_token and secrets.compare_digest(owner_token.encode(), momo_token.encode()):
        raise HTTPException(status_code=503, detail="OTA publisher configuration invalid")
    if secrets.compare_digest(authorization.encode(), f"Bearer {owner_token}".encode()):
        return "owner"
    if momo_token and secrets.compare_digest(authorization.encode(), f"Bearer {momo_token}".encode()):
        if not os.getenv("ESP32_OTA_MOMO_PUBLIC_KEY"):
            raise HTTPException(status_code=503, detail="OTA delegate not configured")
        return "momo"
    raise HTTPException(status_code=401)


def verify_momo_signature(record: str, signature: bytes) -> bool:
    public_key = os.getenv("ESP32_OTA_MOMO_PUBLIC_KEY", "")
    # The delegated key is P-256 ECDSA, not an arbitrary signing algorithm.
    if not public_key or len(public_key) > 512 or not 8 <= len(signature) <= 80:
        return False
    try:
        with tempfile.TemporaryDirectory(prefix="mokart-ota-verify-") as directory:
            key_file = Path(directory) / "public.pem"
            signature_file = Path(directory) / "signature.der"
            key_file.write_text(public_key, encoding="ascii")
            signature_file.write_bytes(signature)
            key_info = subprocess.run(
                ["openssl", "pkey", "-pubin", "-in", str(key_file), "-text", "-noout"],
                capture_output=True, check=True, timeout=5,
            ).stdout
            if b"ASN1 OID: prime256v1" not in key_info:
                return False
            result = subprocess.run(
                ["openssl", "dgst", "-sha256", "-verify", str(key_file),
                 "-signature", str(signature_file)],
                input=record.encode("ascii"), capture_output=True, timeout=5,
            )
            return result.returncode == 0
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return False


@router.put("/{version}.bin", status_code=204)
async def publish(version: int, request: Request, authorization: str = Header(""),
                  x_ota_signature: str = Header("")):
    role = publisher_role(authorization)
    if not 1 <= version <= 0xFFFFFFFF or not x_ota_signature or len(x_ota_signature) > 108:
        raise HTTPException(status_code=400)
    try:
        signature = base64.b64decode(x_ota_signature, validate=True)
    except ValueError:
        raise HTTPException(status_code=400) from None

    image = bytearray()
    async for chunk in request.stream():
        if len(image) + len(chunk) > MAX_IMAGE_SIZE:
            raise HTTPException(status_code=413)
        image.extend(chunk)
    if not image or image[0] != 0xE9:
        raise HTTPException(status_code=400, detail="Invalid ESP32 image")

    current = getattr(request.app.state, "esp32_ota", None)
    if current and version <= current[0]:
        raise HTTPException(status_code=409, detail="Version must increase")

    digest = hashlib.sha256(image).hexdigest()
    record = f"mokart-esp32-v1 {version} {len(image)} {digest}"
    if role == "momo" and not verify_momo_signature(record, signature):
        raise HTTPException(status_code=400, detail="OTA delegate signature invalid")
    manifest = f"{record}\n{x_ota_signature}\n"
    request.app.state.esp32_ota = (version, manifest, bytes(image))
    return Response(status_code=204)


@router.get("/manifest")
async def manifest(request: Request):
    publish_key()
    current = getattr(request.app.state, "esp32_ota", None)
    if current is None:
        return Response(status_code=204)
    return Response(current[1], media_type="text/plain")


@router.get("/{version}.bin")
async def download(version: int, request: Request):
    publish_key()
    current = getattr(request.app.state, "esp32_ota", None)
    if current is None or version != current[0]:
        raise HTTPException(status_code=404)
    return Response(current[2], media_type="application/octet-stream")
