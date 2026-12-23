"""Prediction API tests — no fabricated forecasts."""


def test_prediction_status_insufficient(client):
    res = client.get("/api/predictions/status")
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert data["model_available"] is False
    assert data["harvest_records"] == 0


def test_harvest_prediction_no_fabricated_date(client):
    res = client.get("/api/predictions/harvest?hive_id=HV-001")
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert data["kind"] in (
        "insufficient_data",
        "model_not_trained",
        "experimental_baseline",
    )
    # Without history, must not invent a yield
    if data["kind"] in ("insufficient_data", "model_not_trained"):
        assert data["predicted_harvest_date"] is None
        assert data["predicted_yield_kg"] is None


def test_record_harvest_and_list(client):
    res = client.post(
        "/api/predictions/harvest-records",
        json={
            "hive_id": "HV-001",
            "harvest_date": "2026-06-01",
            "quantity_kg": 3.5,
        },
    )
    assert res.status_code == 201
    res2 = client.get("/api/predictions/harvest-records?hive_id=HV-001")
    assert res2.status_code == 200
    assert res2.get_json()["count"] >= 1


def test_train_without_labels_fails_honestly(client):
    res = client.post("/api/predictions/train")
    assert res.status_code == 400
    body = res.get_json()
    assert body["data"]["status"] == "insufficient_training_data"


def test_prediction_history_endpoint(client):
    res = client.get("/api/predictions/history")
    assert res.status_code == 200
    assert "data" in res.get_json()


def test_existing_health_still_works(client):
    assert client.get("/api/health").status_code == 200


def test_rejects_invalid_harvest_values(client):
    bad_date = client.post("/api/predictions/harvest-records", json={
        "hive_id": "HV-001", "harvest_date": "not-a-date", "quantity_kg": 2.0
    })
    assert bad_date.status_code == 400
    bad_quantity = client.post("/api/predictions/harvest-records", json={
        "hive_id": "HV-001", "harvest_date": "2026-06-01", "quantity_kg": -1
    })
    assert bad_quantity.status_code == 400

def test_prediction_store_persists_records(tmp_path):
    from services.prediction_service import PredictionStore
    db_path = str(tmp_path / "predictions.sqlite3")
    first = PredictionStore(db_path=db_path)
    saved = first.add_harvest({
        "hive_id": "HV-TEST", "harvest_date": "2026-06-01", "quantity_kg": 2.5
    })
    first.close()
    second = PredictionStore(db_path=db_path)
    records = second.list_harvests(hive_id="HV-TEST")
    assert len(records) == 1
    assert records[0]["id"] == saved["id"]
    assert records[0]["quantity_kg"] == 2.5
    second.close()
