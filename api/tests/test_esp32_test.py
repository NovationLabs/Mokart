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



def test_oled_frame_round_trip_and_legacy_compatibility(monkeypatch):
    monkeypatch.setenv("ESP32_TEST_KEY", "test-only-key")
    app = FastAPI()
    app.include_router(router)
    sample = {"device_time": "2026-12-29T12:00:00Z", "rssi_dbm": -60, "uptime_s": 10,
              "firmware_version": 9}
    headers = {"Authorization": "Bearer test-only-key"}
    frame = "01" + "00" * 1022 + "80"
    with TestClient(app) as client:
        assert client.post("/esp32-test/data", json=sample, headers=headers).status_code == 200
        data = client.get("/esp32-test/data").json()["sample"]
        assert data["firmware_version"] == 9 and data["oled_frame"] is None and data["oled_connected"] is None
        payload = {**sample, "oled_connected": True, "oled_frame": frame}
        assert client.post("/esp32-test/data", json=payload).status_code == 401
        assert client.post("/esp32-test/data", json=payload, headers=headers).status_code == 200
        data = client.get("/esp32-test/data").json()["sample"]
        assert data["oled_connected"] is True and data["oled_frame"] == frame
        for invalid in ["00", "gg" * 1024, "00" * 1025]:
            assert client.post("/esp32-test/data", headers=headers,
                               json={**payload, "oled_frame": invalid}).status_code == 422
        assert client.get("/esp32-test/data").json()["sample"]["oled_frame"] == frame
        assert client.post("/esp32-test/data", headers=headers,
                           json={**sample, "oled_connected": False, "oled_frame": None}).status_code == 200
        data = client.get("/esp32-test/data").json()["sample"]
        assert data["oled_connected"] is False and data["oled_frame"] is None



def test_machine_identity_is_reported_by_device(monkeypatch):
    monkeypatch.setenv("ESP32_TEST_KEY", "test-only-key")
    app = FastAPI()
    app.include_router(router)
    sample = {"device_time": "2026-12-29T12:00:00Z", "rssi_dbm": -60, "uptime_s": 12,
              "firmware_version": 11}
    headers = {"Authorization": "Bearer test-only-key"}
    with TestClient(app) as client:
        assert client.post("/esp32-test/data", json=sample, headers=headers).status_code == 200
        old = client.get("/esp32-test/data").json()["sample"]
        assert old["hostname"] is None and old["local_ip"] is None
        identity = {**sample, "hostname": "esp32-demo", "local_ip": "192.168.1.42"}
        assert client.post("/esp32-test/data", json=identity, headers=headers).status_code == 200
        new = client.get("/esp32-test/data").json()["sample"]
        assert new["hostname"] == "esp32-demo" and new["local_ip"] == "192.168.1.42"
        assert client.post("/esp32-test/data", json={**identity, "local_ip": "8.8.8.8"}, headers=headers).status_code == 200
        assert client.get("/esp32-test/data").json()["sample"]["local_ip"] is None
        assert client.post("/esp32-test/data", json={**identity, "hostname": "<script>"}, headers=headers).status_code == 422
        assert client.post("/esp32-test/data", json={**identity, "local_ip": "invalid"}, headers=headers).status_code == 422



def test_canonical_route_and_legacy_alias_share_telemetry(monkeypatch):
    monkeypatch.setenv("ESP32_TEST_KEY", "test-only-key")
    app = FastAPI()
    app.include_router(router)
    sample = {"device_time": "2026-12-29T12:00:00Z", "rssi_dbm": -61, "uptime_s": 12,
              "firmware_version": 11}
    headers = {"Authorization": "Bearer test-only-key"}
    with TestClient(app) as client:
        assert client.get("/esp32").status_code == 200
        old = client.get("/esp32-test", follow_redirects=False)
        assert old.status_code == 307 and old.headers["location"] == "/esp32"
        assert client.post("/esp32/data", json=sample).status_code == 401
        assert client.post("/esp32-test/data", json=sample, headers=headers).status_code == 200
        assert client.get("/esp32/data").json()["sample"]["firmware_version"] == 11
        assert client.post("/esp32/data", json={**sample, "firmware_version": 12}, headers=headers).status_code == 200
        assert client.get("/esp32-test/data").json()["sample"]["firmware_version"] == 12
