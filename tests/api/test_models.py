import json


def test_current_model_reflects_settings(client, settings):
    body = client.get("/api/v1/models/current").json()
    assert body["detector"] == "yolo26s"
    assert body["image_size"] == settings.detection_image_size
    assert body["reid"] is None  # disabled in tests


def test_benchmarks_are_read_from_results(client, tmp_path, monkeypatch):
    monkeypatch.setattr("backend.api.v1.models.RESULTS", tmp_path)
    (tmp_path / "20260101T000000Z.json").write_text(json.dumps({"id": "20260101T000000Z", "runs": []}))
    (tmp_path / "broken.json").write_text("{")
    assert [r["id"] for r in client.get("/api/v1/models/benchmarks").json()] == ["20260101T000000Z"]
    assert client.get("/api/v1/models/benchmarks/20260101T000000Z").status_code == 200
    assert client.get("/api/v1/models/benchmarks/nope").status_code == 404
