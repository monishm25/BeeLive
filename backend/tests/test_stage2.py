"""Stage 2 automated tests."""

import time


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "ok"
    assert data["stage"] in ("2", "3", "complete")
    assert "simulator_running" in data


def test_simulator_start_stop(client, simulator):
    assert simulator.is_running is False

    res = client.post("/api/simulator/start")
    assert res.status_code == 200
    body = res.get_json()
    assert body["status"] == "ok"
    assert body["data"]["running"] is True
    assert simulator.is_running is True

    # Second start is idempotent
    res2 = client.post("/api/simulator/start")
    assert res2.status_code == 200
    assert res2.get_json()["data"]["running"] is True

    res3 = client.post("/api/simulator/stop")
    assert res3.status_code == 200
    assert res3.get_json()["data"]["running"] is False
    assert simulator.is_running is False


def test_current_telemetry_empty_then_filled(client, store):
    res = client.get("/api/telemetry/current")
    assert res.status_code == 200
    assert res.get_json()["status"] == "empty"

    store.add(
        {
            "temperature": 34.1,
            "humidity": 60.0,
            "weight": 42.0,
            "battery": 80,
            "source": "simulation",
            "data_source_label": "SIMULATION",
            "hive_id": "HV-001",
            "device_id": "sim-1",
            "timestamp": "2026-01-01T00:00:00+00:00",
        }
    )

    res2 = client.get("/api/telemetry/current")
    assert res2.status_code == 200
    body = res2.get_json()
    assert body["status"] == "ok"
    assert body["data"]["temperature"] == 34.1
    assert body["data"]["source"] == "simulation"


def test_history_endpoint(client, store):
    for i in range(5):
        store.add(
            {
                "temperature": 30 + i,
                "humidity": 55,
                "weight": 40,
                "battery": 90,
                "source": "simulation",
                "data_source_label": "SIMULATION",
            }
        )

    res = client.get("/api/telemetry/history?limit=3")
    assert res.status_code == 200
    body = res.get_json()
    assert body["status"] == "ok"
    assert body["count"] == 3
    assert len(body["data"]) == 3


def test_history_invalid_limit(client):
    res = client.get("/api/telemetry/history?limit=abc")
    assert res.status_code == 400
    assert res.get_json()["status"] == "error"


def test_valid_telemetry_submission(client):
    payload = {
        "temperature": 33.5,
        "humidity": 62.0,
        "weight": 41.2,
        "battery": 77,
        "hive_id": "HV-001",
        "device_id": "api-client-1",
    }
    res = client.post("/api/telemetry", json=payload)
    assert res.status_code == 201
    body = res.get_json()
    assert body["status"] == "ok"
    assert body["data"]["temperature"] == 33.5
    assert body["data"]["source"] == "api"


def test_invalid_telemetry_submission(client):
    # Empty measurements
    res = client.post("/api/telemetry", json={})
    assert res.status_code == 400

    # Out of range
    res2 = client.post(
        "/api/telemetry",
        json={
            "temperature": 999,
            "humidity": 50,
            "weight": 40,
            "battery": 50,
        },
    )
    assert res2.status_code == 400

    # Not JSON
    res3 = client.post(
        "/api/telemetry",
        data="not-json",
        content_type="text/plain",
    )
    assert res3.status_code == 400


def test_history_size_limit(client, store, app):
    max_size = store.max_size
    for i in range(max_size + 5):
        store.add(
            {
                "temperature": 30,
                "humidity": 50,
                "weight": 40,
                "battery": 80,
                "source": "simulation",
                "data_source_label": "SIMULATION",
                "seq": i,
            }
        )

    assert store.count() == max_size
    res = client.get(f"/api/telemetry/history?limit={max_size + 50}")
    assert res.status_code == 200
    body = res.get_json()
    assert body["count"] == max_size
    assert len(body["data"]) == max_size


def test_simulated_data_labelled(client, simulator, store):
    client.post("/api/simulator/start")
    # Wait for at least one reading
    deadline = time.time() + 3.0
    while store.count() == 0 and time.time() < deadline:
        time.sleep(0.2)

    assert store.count() >= 1
    current = store.get_current()
    assert current is not None
    assert current["source"] == "simulation"
    assert current["data_source_label"] == "SIMULATION"

    status = client.get("/api/simulator/status").get_json()["data"]
    assert status["running"] is True
    assert "Physical ESP32 is not connected" in status["note"]

    client.post("/api/simulator/stop")
