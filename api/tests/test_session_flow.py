from uuid import uuid4

from sqlalchemy import text

PASSWORD = "Fixture-password-01!"


def register(client):
    email = f"{uuid4().hex}@example.com"
    response = client.post("/auth/register", json={
        "email": email,
        "password": PASSWORD,
        "confirm_password": PASSWORD,
    })
    assert response.status_code == 200, response.text
    return response.json()


def bearer(auth_response):
    return {"Authorization": f"Bearer {auth_response['session']['access_token']}"}


def test_health_checks_database(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_login_session_ingestion_and_analysis(client, db_connection):
    driver = register(client)
    writer = register(client)
    db_connection.execute(
        text("UPDATE users SET role = 'admin' WHERE id = :id"),
        {"id": writer["user"]["id"]},
    )

    login = client.post("/auth/login", json={
        "email": driver["user"]["email"],
        "password": PASSWORD,
    })
    assert login.status_code == 200, login.text
    assert login.json()["user"]["id"] == driver["user"]["id"]
    driver_headers = bearer(login.json())

    created = client.post("/sessions/", headers=driver_headers, json={
        "user_id": writer["user"]["id"],
        "kart": "Kart 01",
    })
    assert created.status_code == 200, created.text
    session = created.json()
    assert session["user_id"] == driver["user"]["id"]
    assert session["kart"] == "Kart 01"
    assert session in client.get("/sessions/", headers=driver_headers).json()

    session_path = f"/sessions/{session['id']}"
    sensor_path = f"{session_path}/sensor-data"
    for timestamp, x in ((1100, 3.0), (1000, 2.0)):
        ingested = client.post(sensor_path, headers=bearer(writer), json={
            "session_id": session["id"],
            "timestamp": timestamp,
            "uwb_x": x,
            "uwb_y": 5.0,
            "imu_ax": 0.5,
        })
        assert ingested.status_code == 200, ingested.text
        assert ingested.json()["session_id"] == session["id"]
        assert ingested.json()["timestamp"] == timestamp

    page = client.get(sensor_path, headers=driver_headers, params={"limit": 1, "offset": 1})
    assert page.status_code == 200, page.text
    assert [point["timestamp"] for point in page.json()] == [1100]

    trajectory = client.get(f"{session_path}/trajectory", headers=driver_headers)
    assert trajectory.status_code == 200, trajectory.text
    assert trajectory.json() == [
        {"timestamp": 1000, "x": 2.0, "y": 5.0, "steering_angle": None},
        {"timestamp": 1100, "x": 3.0, "y": 5.0, "steering_angle": None},
    ]

    stats = client.get(f"{session_path}/stats", headers=driver_headers)
    assert stats.status_code == 200, stats.text
    assert stats.json()["total_points"] == 2
    assert stats.json()["duration_ms"] == 100
    assert stats.json()["steering_coverage"] == 0


def test_sessions_enforce_owner_and_writer_permissions(client):
    owner = register(client)
    other = register(client)
    response = client.post("/sessions/", headers=bearer(owner), json={"kart": "Kart 02"})
    assert response.status_code == 200, response.text
    session_id = response.json()["id"]
    path = f"/sessions/{session_id}/sensor-data"

    assert client.get(path).status_code == 401
    assert client.get(path, headers=bearer(other)).status_code == 404
    assert client.get("/sessions/", headers=bearer(other)).json() == []
    denied = client.post(path, headers=bearer(owner), json={
        "session_id": session_id,
        "timestamp": 1000,
    })
    assert denied.status_code == 403
    assert client.get(path, headers=bearer(owner)).status_code == 404


def test_wrong_password_returns_unauthorized(client):
    driver = register(client)
    denied = client.post("/auth/login", json={
        "email": driver["user"]["email"],
        "password": "Incorrect-password!",
    })
    assert denied.status_code == 401
