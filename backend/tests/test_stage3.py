"""Stage 3 MQTT and device-status tests (broker mocked / injected)."""

from datetime import datetime, timedelta, timezone


def test_mqtt_disabled_startup(client, mqtt_service):
    assert mqtt_service.status()["enabled"] is False
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.get_json()
    assert body["status"] == "ok"
    assert body["mqtt_enabled"] is False
    assert body["mqtt_connected"] is False


def test_mqtt_status_endpoint(client):
    res = client.get("/api/mqtt/status")
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert data["enabled"] is False
    assert "broker_host" in data
    assert "note" in data


def test_valid_mqtt_telemetry_processing(mqtt_service, store, devices):
    payload = {
        "device_id": "esp32-hive-01",
        "hive_id": "hive-01",
        "temperature": 34.2,
        "humidity": 61.5,
        "weight": 42.8,
        "battery": 81,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    mqtt_service.process_payload_for_tests(payload, topic="beelive/esp32-hive-01/telemetry")

    assert store.count() == 1
    current = store.get_current()
    assert current["source"] == "mqtt"
    assert current["data_source_label"] == "MQTT_DEVICE"
    assert current["device_id"] == "esp32-hive-01"
    assert current["ingestion"] == "mqtt"

    dev = devices.get_device("esp32-hive-01")
    assert dev is not None
    assert dev["status"] == "connected"
    assert dev["last_source"] == "mqtt"


def test_malformed_json_rejection(mqtt_service, store):
    class _Msg:
        topic = "beelive/x/telemetry"
        payload = b"not-json{{"

    before = store.count()
    mqtt_service._on_message(None, None, _Msg())
    assert store.count() == before
    assert mqtt_service.status()["messages_rejected"] >= 1


def test_invalid_sensor_values_rejection(mqtt_service, store):
    before = store.count()
    mqtt_service.process_payload_for_tests(
        {
            "device_id": "bad",
            "temperature": 9999,
            "humidity": 50,
            "weight": 40,
            "battery": 50,
        }
    )
    assert store.count() == before
    assert mqtt_service.status()["messages_rejected"] >= 1


def test_mqtt_connection_failure_handling(mqtt_service):
    # Disabled service start should not crash and should report disabled
    status = mqtt_service.start()
    assert status["enabled"] is False
    assert status["connected"] is False


def test_device_status_freshness(devices, store):
    store.add(
        {
            "device_id": "dev-fresh",
            "hive_id": "H1",
            "temperature": 33,
            "humidity": 60,
            "weight": 41,
            "battery": 70,
            "source": "mqtt",
            "data_source_label": "MQTT_DEVICE",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    # store.add is patched in app to track — but in unit test we may need observe
    # After create_app, store.add is wrapped. Using store from fixture is wrapped.
    dev = devices.get_device("dev-fresh")
    assert dev is not None
    assert dev["status"] in ("connected", "simulation")


def test_device_stale_status(devices):
    old = (datetime.now(timezone.utc) - timedelta(seconds=10)).isoformat()
    devices.observe(
        "dev-stale",
        {
            "device_id": "dev-stale",
            "source": "mqtt",
            "timestamp": old,
            "temperature": 30,
            "humidity": 50,
            "weight": 40,
            "battery": 50,
        },
    )
    # DEVICE_STALE_SEC=5 in TestConfig → age 10s → stale
    status = devices.get_device("dev-stale")["status"]
    assert status == "stale"


def test_simulation_vs_mqtt_separation(mqtt_service, store, devices, simulator, client):
    # Simulation path
    client.post("/api/simulator/start")
    import time
    deadline = time.time() + 3
    while store.count() == 0 and time.time() < deadline:
        time.sleep(0.15)
    client.post("/api/simulator/stop")

    sim_reading = store.get_current()
    assert sim_reading["source"] == "simulation"

    # MQTT path
    mqtt_service.process_payload_for_tests(
        {
            "device_id": "esp32-real-01",
            "hive_id": "hive-02",
            "temperature": 35.0,
            "humidity": 58.0,
            "weight": 43.0,
            "battery": 90,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    mqtt_reading = store.get_current()
    assert mqtt_reading["source"] == "mqtt"
    assert mqtt_reading["device_id"] == "esp32-real-01"

    sim_dev = devices.get_device(sim_reading["device_id"])
    mqtt_dev = devices.get_device("esp32-real-01")
    assert sim_dev["status"] == "simulation"
    assert mqtt_dev["status"] == "connected"


def test_existing_endpoints_still_work(client):
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/telemetry/current").status_code == 200
    assert client.get("/api/telemetry/history").status_code == 200
    assert client.get("/api/simulator/status").status_code == 200
    assert client.get("/api/devices").status_code == 200


def test_devices_list_and_get(client, mqtt_service):
    mqtt_service.process_payload_for_tests(
        {
            "device_id": "esp32-list-1",
            "hive_id": "H",
            "temperature": 32,
            "humidity": 55,
            "weight": 40,
            "battery": 60,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    res = client.get("/api/devices")
    assert res.status_code == 200
    assert res.get_json()["count"] >= 1

    res2 = client.get("/api/devices/esp32-list-1/status")
    assert res2.status_code == 200
    assert res2.get_json()["data"]["device_id"] == "esp32-list-1"

    res3 = client.get("/api/devices/does-not-exist")
    assert res3.status_code == 404
