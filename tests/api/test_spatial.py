import pytest

pytest.importorskip("cv2")

BODY = {
    "image_points": [[0.1, 0.9], [0.9, 0.9], [0.7, 0.5], [0.3, 0.5]],
    "floor_points": [[10, 20], [20, 20], [20, 10], [10, 10]],
}


def add_camera(client) -> str:
    r = client.post("/api/v1/cameras", json={"name": "Gate", "kind": "webcam", "target": "0"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_calibration_round_trip_and_persistence(client, settings, tmp_path):
    cid = add_camera(client)
    r = client.put(f"/api/v1/calibration/{cid}", json=BODY)
    assert r.status_code == 200, r.text
    assert r.json()["error_m"] < 0.01
    assert len(r.json()["coverage"]) >= 4
    assert [c["camera_id"] for c in client.get("/api/v1/calibration").json()] == [cid]
    stored = tmp_path / "calibration.json"
    assert stored.is_file()
    assert oct(stored.stat().st_mode & 0o777) == "0o600"
    spatial = client.get("/api/v1/spatial").json()
    assert spatial["width"] == 200
    assert [c["camera_id"] for c in spatial["cameras"]] == [cid]
    assert client.delete(f"/api/v1/calibration/{cid}").status_code == 204
    assert client.get("/api/v1/calibration").json() == []


def test_calibration_errors(client):
    assert client.put("/api/v1/calibration/nope", json=BODY).status_code == 404
    cid = add_camera(client)
    bad = {**BODY, "image_points": [[0.1, 0.1], [0.2, 0.2], [0.3, 0.3], [0.4, 0.4]]}
    r = client.put(f"/api/v1/calibration/{cid}", json=bad)
    assert r.status_code == 422
    assert "one line" in r.json()["detail"]
    assert client.delete(f"/api/v1/calibration/{cid}").status_code == 404


def test_scan_checks_the_camera_and_field_of_view(client):
    assert client.post("/api/v1/spatial/scan/nope").status_code == 404
    assert client.post("/api/v1/spatial/scan/nope?fov=10").status_code == 422  # field of view out of range


def test_room_mode_is_a_setting(client):
    r = client.put("/api/v1/settings", json={"floor_plan": "room", "room_width": 5.5, "room_depth": 4})
    assert r.status_code == 200, r.text
    spatial = client.get("/api/v1/spatial").json()
    assert (spatial["width"], spatial["height"], spatial["cell"]) == (5.5, 4.0, 0.5)
    assert client.put("/api/v1/settings", json={"room_width": 1}).status_code == 422  # at least 2 m
