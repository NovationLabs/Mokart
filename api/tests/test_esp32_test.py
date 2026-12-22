from fastapi import FastAPI
from fastapi.testclient import TestClient

from esp32_test.routes import router


def test_esp32_telemetry_requires_configured_key(monkeypatch):
    app = FastAPI()
    app.include_router(router)
    with TestClient(app) as client:
        monkeypatch.delenv("ESP32_TEST_KEY", raising=False)
        assert client.get("/esp32-test").status_code == 404
        assert client.get("/esp32-test/data").status_code == 404

        monkeypatch.setenv("ESP32_TEST_KEY", "test-only-key")
        headers = {"Authorization": "Bearer test-only-key"}
        sample = {"device_time": "2026-12-21T12:00:00Z", "rssi_dbm": -67, "uptime_s": 42}
        assert client.get("/esp32-test").status_code == 200
        assert client.get("/esp32-test/data").status_code == 401
        assert client.post("/esp32-test/data", json=sample).status_code == 401
        assert client.get("/esp32-test/data", headers=headers).json() == {"sample": None}
        assert client.post("/esp32-test/data", headers=headers, json=sample).status_code == 200
        response = client.get("/esp32-test/data", headers=headers).json()["sample"]
        assert response["device_time"] == sample["device_time"]
        assert response["rssi_dbm"] == -67
        assert response["uptime_s"] == 42
        assert response["received_at"]
        assert client.post("/esp32-test/data", headers=headers, json={**sample, "rssi_dbm": 2}).status_code == 422
