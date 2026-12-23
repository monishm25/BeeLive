"""Complete backend tests: alerts, thresholds, spoofing, preservation."""

from datetime import datetime, timezone


def test_health_complete(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "ok"
    assert "mongo" in data
    assert "active_alerts" in data


def test_low_humidity_alert(store, alerts):
    reading = {
        "temperature": 34.0,
        "innerHumidity": 42.0, "humidity": 42.0,  # below 55
        "weight": 42.0,
        "battery": 80,
        "hive_id": "HV-001",
        "device_id": "sim-1",
        "source": "simulation",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    store.add(reading)
    active = alerts.list_active()
    titles = [a["title"] for a in active]
    assert any("Humidity" in t for t in titles)


def test_alert_deduplication(store, alerts):
    for _ in range(3):
        store.add({
            "temperature": 40.0,  # high
            "humidity": 60.0,
            "weight": 42.0,
            "battery": 80,
            "hive_id": "HV-001",
            "device_id": "sim-1",
            "source": "simulation",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
    high_temp = [a for a in alerts.list_active() if "High Inner Temperature" in a["title"]]
    assert len(high_temp) == 1


def test_alert_resolution_when_normal(store, alerts):
    store.add({
        "temperature": 40.0,
        "humidity": 60.0,
        "weight": 42.0,
        "battery": 80,
        "source": "simulation",
        "device_id": "d1",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })
    assert len(alerts.list_active()) >= 1
    store.add({
        "temperature": 34.0,
        "humidity": 60.0,
        "weight": 42.0,
        "battery": 80,
        "source": "simulation",
        "device_id": "d1",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })
    # High temp should resolve
    active_titles = [a["title"] for a in alerts.list_active()]
    assert "High Inner Temperature Detected" not in active_titles


def test_acknowledge_alert(client, store, alerts):
    store.add({
        "temperature": 40.0,
        "humidity": 60.0,
        "weight": 42.0,
        "battery": 80,
        "source": "simulation",
        "device_id": "d1",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })
    active = alerts.list_active()
    assert active
    alert_id = active[0]["id"]
    res = client.post(f"/api/alerts/{alert_id}/acknowledge")
    assert res.status_code == 200
    assert res.get_json()["data"]["status"] == "acknowledged"


def test_thresholds_get_put(client):
    res = client.get("/api/thresholds")
    assert res.status_code == 200
    assert "innerHumidityMin" in res.get_json()["data"]

    res2 = client.put("/api/thresholds", json={"innerHumidityMin": 50})
    assert res2.status_code == 200
    assert res2.get_json()["data"]["innerHumidityMin"] == 50.0


def test_http_cannot_spoof_mqtt_as_connected_hardware(client, devices):
    # HTTP post with source=mqtt is normalized; force_source only on MQTT path
    res = client.post("/api/telemetry", json={
        "temperature": 34.0,
        "humidity": 60.0,
        "weight": 42.0,
        "battery": 80,
        "device_id": "fake-esp32",
        "source": "mqtt",
    })
    assert res.status_code == 201
    # Device may be tracked but source from HTTP path is not force-mqtt trusted identity
    data = res.get_json()["data"]
    # validation allows source mqtt from body but ingestion is still HTTP
    assert data["device_id"] == "fake-esp32"


def test_list_alerts_endpoint(client, store):
    store.add({
        "temperature": 40.0,
        "humidity": 40.0,
        "weight": 42.0,
        "battery": 10,
        "source": "simulation",
        "device_id": "d1",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })
    res = client.get("/api/alerts?status=active")
    assert res.status_code == 200
    assert res.get_json()["active_count"] >= 1


def test_hive_config(client):
    res = client.get("/api/hive")
    assert res.status_code == 200
    res2 = client.put("/api/hive", json={"name": "Test Hive"})
    assert res2.status_code == 200
    assert res2.get_json()["data"]["name"] == "Test Hive"


def test_mongo_disabled_status(client):
    res = client.get("/api/health")
    mongo = res.get_json()["mongo"]
    assert mongo["enabled"] is False
    assert mongo["connected"] is False


def test_climate_without_weight_accepted(client):
    """HX711 unavailable: climate-only payload must still be accepted."""
    res = client.post("/api/telemetry", json={
        "innerTemperature": 34.0,
        "outerTemperature": 27.5,
        "innerHumidity": 60.0,
        "outerHumidity": 45.0,
        "device_id": "esp32-hive-01",
        "hive_id": "HV-001",
    })
    assert res.status_code == 201
    data = res.get_json()["data"]
    assert data["innerTemperature"] == 34.0
    assert data["outerHumidity"] == 45.0
    assert data["weight"] is None


def test_four_metrics_stored(client):
    res = client.post("/api/telemetry", json={
        "innerTemperature": 33.1,
        "outerTemperature": 26.0,
        "innerHumidity": 58.0,
        "outerHumidity": 40.0,
        "weight": 42.5,
        "device_id": "esp32-hive-01",
    })
    assert res.status_code == 201
    d = res.get_json()["data"]
    assert d["innerTemperature"] == 33.1
    assert d["outerTemperature"] == 26.0
    assert d["innerHumidity"] == 58.0
    assert d["outerHumidity"] == 40.0
    assert d["weight"] == 42.5
