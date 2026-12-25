import base64
import hashlib

from fastapi import FastAPI
from fastapi.testclient import TestClient

from esp32_ota.routes import MAX_IMAGE_SIZE, router


def test_ota_publishes_one_version_at_a_time(monkeypatch):
    app = FastAPI()
    app.include_router(router)
    base = "/esp32-ota"
    image = b"\xe9example"
    signature = base64.b64encode(b"example signature").decode()
    headers = {"Authorization": "Bearer test-publisher", "X-OTA-Signature": signature}

    with TestClient(app) as client:
        monkeypatch.delenv("ESP32_OTA_PUBLISH_KEY", raising=False)
        assert client.get(f"{base}/manifest").status_code == 404

        monkeypatch.setenv("ESP32_OTA_PUBLISH_KEY", "test-publisher")
        assert client.get(f"{base}/manifest").status_code == 204
        assert client.put(f"{base}/2.bin", content=image).status_code == 401
        assert client.get(f"{base}/2.bin").status_code == 404
        for version, sig, body, status in (
            (0, signature, image, 400),
            (2**32, signature, image, 400),
            (2, "", image, 400),
            (2, "A" * 112, image, 400),
            (2, "!", image, 400),
            (2, signature, b"", 400),
            (2, signature, b"invalid", 400),
            (2, signature, image + bytes(MAX_IMAGE_SIZE), 413),
        ):
            response = client.put(f"{base}/{version}.bin", content=body,
                                  headers={**headers, "X-OTA-Signature": sig})
            assert response.status_code == status
        assert client.get(f"{base}/manifest").status_code == 204
        assert client.put(f"{base}/2.bin", headers=headers, content=image).status_code == 204
        digest = hashlib.sha256(image).hexdigest()
        assert client.get(f"{base}/manifest").text == f"mokart-esp32-v1 2 {len(image)} {digest}\n{signature}\n"
        assert client.get(f"{base}/2.bin").content == image
        assert client.put(f"{base}/1.bin", headers=headers, content=image).status_code == 409
        assert client.get(f"{base}/1.bin").status_code == 404
