"""Integration tests for Gateway configuration presets API endpoints."""

from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from services.gateway.main import app as gateway_app
from shared.db import apply_migrations, connect
from shared.queries_jobs import get_job
from shared.queries_presets import create_preset


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM config_presets;")
    conn.execute("DELETE FROM job_logs;")
    conn.execute("DELETE FROM jobs;")
    conn.commit()
    conn.close()
    yield


def test_api_list_and_create_presets():
    client = TestClient(gateway_app)

    # Initial list is empty
    resp = client.get("/api/presets")
    assert resp.status_code == 200
    assert resp.json()["presets"] == []

    # Create new preset
    payload = {
        "name": "B2B Thought Leadership",
        "description": "Deep Architectural Essay for Blog and LinkedIn Carousel",
        "is_default": True,
        "formats": ["blog", "carousel"],
        "templates": {"blog": "classic", "carousel": "classic"},
        "target_channels": ["linkedin"],
        "image_method": "code_rendered",
        "include_infographics": True,
    }
    create_resp = client.post("/api/presets", json=payload)
    assert create_resp.status_code == 201
    preset_data = create_resp.json()
    assert preset_data["name"] == "B2B Thought Leadership"
    assert preset_data["is_default"] is True
    assert preset_data["target_channels"] == ["linkedin"]

    # Duplicate name should return 409 Conflict
    dup_resp = client.post("/api/presets", json=payload)
    assert dup_resp.status_code == 409
    assert "already exists" in dup_resp.json()["detail"]

    # Blank name should return 422
    invalid_resp = client.post("/api/presets", json={"name": "   "})
    assert invalid_resp.status_code == 422


def test_api_get_and_update_preset():
    client = TestClient(gateway_app)
    p = create_preset(name="Original Preset", formats=["blog"])

    # Get by ID
    get_resp = client.get(f"/api/presets/{p['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["name"] == "Original Preset"

    # Unknown ID returns 404
    assert client.get("/api/presets/non_existent").status_code == 404

    # Update preset
    update_resp = client.put(
        f"/api/presets/{p['id']}",
        json={"name": "Renamed Preset", "image_method": "ai", "formats": ["video"]},
    )
    assert update_resp.status_code == 200
    updated = update_resp.json()
    assert updated["name"] == "Renamed Preset"
    assert updated["image_method"] == "ai"
    assert updated["formats"] == ["video"]


def test_api_set_default_and_delete_preset():
    client = TestClient(gateway_app)
    p1 = create_preset(name="Preset 1", is_default=True)
    p2 = create_preset(name="Preset 2", is_default=False)

    # Set p2 as default
    def_resp = client.post(f"/api/presets/{p2['id']}/default")
    assert def_resp.status_code == 200
    assert def_resp.json()["is_default"] is True

    # Delete p1
    del_resp = client.delete(f"/api/presets/{p1['id']}")
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "deleted"

    # Subsequent get returns 404
    assert client.get(f"/api/presets/{p1['id']}").status_code == 404


def test_api_create_job_with_preset_id():
    client = TestClient(gateway_app)
    preset = create_preset(
        name="Automated Audio Video",
        formats=["carousel", "video"],
        templates={"carousel": "story", "video": "tips"},
        target_channels=["instagram", "x"],
        image_method="code_rendered",
        include_infographics=False,
    )

    with patch("services.gateway.routes_jobs._trigger_orchestrator"):
        job_resp = client.post(
            "/api/jobs",
            json={
                "source_kind": "text",
                "source_value": "Future of Autonomous Agents",
                "video_path": "data/recordings/demo.mp4",
                "preset_id": preset["id"],
            },
        )
        assert job_resp.status_code == 201
        job_id = job_resp.json()["id"]

    job = get_job(job_id)
    assert job is not None
    opts = job["options"]
    # Formats and templates populated from preset
    assert opts["formats"] == ["carousel", "video"]
    assert opts["templates"]["carousel"] == "story"
    assert opts["templates"]["video"] == "tips"
    assert opts["target_channels"] == ["instagram", "x"]
    assert opts["include_infographics"] is False
    assert opts["preset_id"] == preset["id"]
    assert opts["preset_name"] == "Automated Audio Video"
