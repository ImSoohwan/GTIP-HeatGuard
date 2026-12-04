from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from wbgt_pilot.app import create_app
from wbgt_pilot.settings import Settings


@pytest.mark.parametrize(
    ("environment", "camera", "other_camera", "scenes"),
    [
        ("indoor", "indoor-work", "outdoor-close", {"indoor-work", "linked-views"}),
        ("outdoor", "outdoor-wide", "indoor-work", {"outdoor-work"}),
    ],
)
def test_demo_replay_requires_session_and_filters_assets(
    tmp_path: Path, environment: str, camera: str, other_camera: str, scenes: set[str]
) -> None:
    settings = Settings(
        data_dir=tmp_path,
        site_environment=environment,
        heat_simulation=True,
        heat_workload="moderate",
        heat_acclimatization="unacclimatized",
        heat_clothing="work_clothes",
        supervisor_username="supervisor",
        supervisor_password="local-test-supervisor-password",
    )
    with TestClient(create_app(settings=settings)) as client:
        assert client.get("/demo/replay").status_code == 401
        assert client.get(f"/demo/replay/{camera}.mp4").status_code == 401
        response = client.post(
            "/auth/login",
            json={"username": "supervisor", "password": "local-test-supervisor-password"},
        )
        assert response.status_code == 204
        replay = client.get("/demo/replay")
        assert replay.headers["cache-control"] == "private, no-store"
        data = replay.json()
        assert {scene["id"] for scene in data["scenes"]} == scenes
        assert data["workload_floor"] == "moderate"
        assert data["action_limits_c"]["heavy"] == 23
        video = client.get(f"/demo/replay/{camera}.mp4", headers={"Range": "bytes=0-31"})
        assert video.status_code == 206
        assert video.headers["content-type"] == "video/mp4"
        assert video.headers["cache-control"] == "private, no-store"
        assert len(video.content) == 32
        assert client.get(f"/demo/replay/{other_camera}.mp4").status_code == 404
        assert client.get("/demo/replay/tracks.json").status_code == 404

        if environment == "indoor":
            linked = next(scene for scene in data["scenes"] if scene["identity"] == "linked")
            first, second = linked["cameras"]
            a = next(frame for frame in first["frames"] if frame["time"] == 3.1667)
            b = next(frame for frame in second["frames"] if frame["time"] == 3.1667)
            assert a["tracks"][0]["id"] == b["tracks"][0]["id"]
            assert a["tracks"][0]["level"] == "heavy"
            assert b["tracks"][0]["reference_box"] is True
            assert b["tracks"][0]["score"] is None
        else:
            first, second = data["scenes"][0]["cameras"]
            ids = [
                {track["id"] for frame in item["frames"] for track in frame["tracks"]}
                for item in (first, second)
            ]
            assert ids[0] and ids[1] and ids[0].isdisjoint(ids[1])
            for view in (first, second):
                for frame in view["frames"]:
                    for track in frame["tracks"]:
                        left, top, right, bottom = track["box"]
                        if track["score"] is not None:
                            assert (right - left) * view["width"] >= 15
                            assert (bottom - top) * view["height"] >= 35
        logout = client.post("/auth/logout", headers={"X-CSRF-Token": client.cookies["wbgt_csrf"]})
        assert logout.status_code == 204
        assert client.get("/demo/replay").status_code == 401
        assert client.get(f"/demo/replay/{camera}.mp4").status_code == 401


@pytest.mark.parametrize("emulate", [True, False])
def test_demo_replay_routes_do_not_exist_outside_sensor_simulation(
    tmp_path: Path, emulate: bool
) -> None:
    settings = Settings(data_dir=tmp_path, heat_emulate=emulate)
    with TestClient(create_app(settings=settings)) as client:
        assert client.get("/demo/replay").status_code == 404
        assert client.get("/demo/replay/indoor-work.mp4").status_code == 404
