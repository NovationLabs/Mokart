import base64
import hashlib
import os
import secrets

from fastapi import APIRouter, Header, HTTPException, Request, Response

router = APIRouter(prefix="/esp32-ota", tags=["ESP32 OTA"])
MAX_IMAGE_SIZE = 0x140000


def publish_key() -> str:
    key = os.getenv("ESP32_OTA_PUBLISH_KEY")
    if not key:
        raise HTTPException(status_code=404)
    return key


@router.put("/{version}.bin", status_code=204)
async def publish(version: int, request: Request, authorization: str = Header(""),
                  x_ota_signature: str = Header("")):
    if not secrets.compare_digest(authorization.encode(), f"Bearer {publish_key()}".encode()):
        raise HTTPException(status_code=401)
    if not 1 <= version <= 0xFFFFFFFF or not x_ota_signature or len(x_ota_signature) > 108:
        raise HTTPException(status_code=400)
    try:
        base64.b64decode(x_ota_signature, validate=True)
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
    manifest = f"mokart-esp32-v1 {version} {len(image)} {digest}\n{x_ota_signature}\n"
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
