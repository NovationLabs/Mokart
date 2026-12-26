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


def test_delegated_publisher_requires_dev_and_its_own_signature(monkeypatch, tmp_path):
    import subprocess

    app = FastAPI()
    app.include_router(router)
    base = "/esp32-ota"
    image = b"\xe9delegate-example"
    key = tmp_path / "delegate.pem"
    wrong_key = tmp_path / "other.pem"
    for path in (key, wrong_key):
        subprocess.run(["openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout",
                        "-out", str(path)], check=True, capture_output=True)
    public = subprocess.run(["openssl", "pkey", "-in", str(key), "-pubout"],
                            check=True, capture_output=True).stdout.decode()

    def sign(version, body=image, signer=key):
        record = f"mokart-esp32-v1 {version} {len(body)} {hashlib.sha256(body).hexdigest()}"
        der = subprocess.run(["openssl", "dgst", "-sha256", "-sign", str(signer)],
                             input=record.encode(), check=True, capture_output=True).stdout
        return base64.b64encode(der).decode()

    def headers(signature):
        return {"Authorization": "Bearer delegate-token", "X-OTA-Signature": signature}

    monkeypatch.setenv("ESP32_OTA_PUBLISH_KEY", "owner-token")
    monkeypatch.setenv("ESP32_OTA_MOMO_PUBLISH_KEY", "delegate-token")
    monkeypatch.setenv("ESP32_OTA_MOMO_PUBLIC_KEY", public)
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "dev")
    with TestClient(app) as client:
        monkeypatch.delenv("ESP32_OTA_MOMO_ENABLED", raising=False)
        assert client.put(f"{base}/2.bin", content=image, headers=headers(sign(2))).status_code == 401
        monkeypatch.setenv("ESP32_OTA_MOMO_ENABLED", "1")
        monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "production")
        assert client.put(f"{base}/2.bin", content=image, headers=headers(sign(2))).status_code == 401
        monkeypatch.setenv("RAILWAY_ENVIRONMENT_NAME", "dev")
        monkeypatch.delenv("ESP32_OTA_MOMO_PUBLIC_KEY")
        assert client.put(f"{base}/2.bin", content=image, headers=headers(sign(2))).status_code == 503
        monkeypatch.setenv("ESP32_OTA_MOMO_PUBLIC_KEY", public)
        assert client.put(f"{base}/2.bin", content=image, headers=headers(sign(2, signer=wrong_key))).status_code == 400
        assert client.put(f"{base}/2.bin", content=image, headers=headers(sign(3))).status_code == 400
        assert client.put(f"{base}/2.bin", content=image + b"changed", headers=headers(sign(2))).status_code == 400
        assert client.get(f"{base}/manifest").status_code == 204
        assert client.put(f"{base}/2.bin", content=image, headers=headers(sign(2))).status_code == 204
        assert client.get(f"{base}/2.bin").content == image
        assert client.put(f"{base}/2.bin", content=image, headers=headers(sign(2))).status_code == 409
        monkeypatch.setenv("ESP32_OTA_MOMO_PUBLISH_KEY", "owner-token")
        assert client.put(f"{base}/3.bin", content=image, headers={
            "Authorization": "Bearer owner-token", "X-OTA-Signature": sign(3),
        }).status_code == 503
        monkeypatch.setenv("ESP32_OTA_MOMO_PUBLISH_KEY", "delegate-token")
        # The owner's existing path and token still work.
        assert client.put(f"{base}/3.bin", content=image, headers={
            "Authorization": "Bearer owner-token", "X-OTA-Signature": sign(3),
        }).status_code == 204
        monkeypatch.setenv("ESP32_OTA_MOMO_ENABLED", "0")
        assert client.put(f"{base}/4.bin", content=image, headers=headers(sign(4))).status_code == 401
