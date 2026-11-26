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
    assert spatial["width"] == 6  # one 6 m x 5 m room until you draw your floor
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


ROOM = {"id": "room-1", "name": "Office", "x": 0, "y": 0, "width": 5.5, "depth": 4}


def test_floor_plan_round_trip_sets_the_floor_size(client, tmp_path):
    assert [r["width"] for r in client.get("/api/v1/spatial/layout").json()["rooms"]] == [6]
    plan = {
        "rooms": [ROOM, {**ROOM, "id": "hall", "name": "Hall", "x": 5.5, "width": 3}],
        "walls": [{"x1": 2, "y1": 0, "x2": 2, "y2": 3}],
        "doors": [{"x1": 5.5, "y1": 1, "x2": 5.5, "y2": 1.9}],
        "cameras": [{"camera_id": "cam-x", "x": 0.1, "y": 2, "heading": 0}],
    }
    r = client.put("/api/v1/spatial/layout", json=plan)
    assert r.status_code == 200, r.text
    assert (tmp_path / "floor_layout.json").is_file()
    assert client.get("/api/v1/spatial/layout").json()["doors"] == plan["doors"]
    spatial = client.get("/api/v1/spatial").json()
    assert (spatial["width"], spatial["height"], spatial["cell"]) == (8.5, 4.0, 0.5)
    overlap = {**plan, "rooms": [ROOM, {**ROOM, "id": "hall", "x": 2}]}
    assert client.put("/api/v1/spatial/layout", json=overlap).status_code == 422
    narrow = {**plan, "doors": [{"x1": 1, "y1": 0, "x2": 1.1, "y2": 0}]}
    assert client.put("/api/v1/spatial/layout", json=narrow).status_code == 422


def test_adding_a_room_on_the_left_moves_calibrations_with_the_floor(client):
    cid = add_camera(client)
    assert client.put(f"/api/v1/calibration/{cid}", json=BODY).status_code == 200
    east = {**ROOM, "x": 4, "width": 30, "depth": 30}
    moved = {"rooms": [east, {**ROOM, "id": "west", "width": 4}], "shift": [4, 0]}
    assert client.put("/api/v1/spatial/layout", json=moved).status_code == 200
    cal = client.get("/api/v1/calibration").json()[0]
    assert cal["floor_points"][0] == [14, 20]
    assert cal["error_m"] < 0.01


def test_removing_a_camera_drops_its_position(client):
    cid = add_camera(client)
    pin = {"camera_id": cid, "x": 1, "y": 1, "heading": 90}
    assert client.put("/api/v1/spatial/layout", json={"rooms": [ROOM], "cameras": [pin]}).status_code == 200
    assert client.delete(f"/api/v1/cameras/{cid}").status_code == 204
    assert client.get("/api/v1/spatial/layout").json()["cameras"] == []
