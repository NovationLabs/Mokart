from fastapi import FastAPI
from fastapi.testclient import TestClient

from esp32_test.routes import router


def test_esp32_telemetry_public_read_and_authenticated_write(monkeypatch):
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
        assert client.get("/esp32-test/data").status_code == 200
        assert client.post("/esp32-test/data", json=sample).status_code == 401
        assert client.post("/esp32-test/data", headers={"Authorization": "Bearer wrong-key"}, json=sample).status_code == 401
        assert client.get("/esp32-test/data").json() == {"sample": None}
        assert client.post("/esp32-test/data", headers=headers, json=sample).status_code == 200
        response = client.get("/esp32-test/data").json()["sample"]
        assert response["device_time"] == sample["device_time"]
        assert response["rssi_dbm"] == -67
        assert response["uptime_s"] == 42
        assert response["received_at"]
        assert response["imu"] is None
        imu = {"ax_g": 0.02, "ay_g": -0.05, "az_g": 1.0, "gx_dps": 0.3,
               "gy_dps": -0.8, "gz_dps": 0.1, "temperature_c": 24.5}
        assert client.post("/esp32-test/data", headers=headers, json={**sample, "imu": imu}).status_code == 200
        assert client.get("/esp32-test/data").json()["sample"]["imu"] == imu
        assert client.post("/esp32-test/data", headers=headers, json={**sample, "imu": {"ax_g": 1}}).status_code == 422
        assert client.post("/esp32-test/data", headers=headers, json={**sample, "rssi_dbm": 2}).status_code == 422
