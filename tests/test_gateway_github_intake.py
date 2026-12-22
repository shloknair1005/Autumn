"""Unit tests for Gateway GitHub repository intake and matching endpoint."""

import pytest
from fastapi.testclient import TestClient
from services.gateway.main import app
from shared.queries_jobs import create_job
from shared.queries_content import save_template_draft, get_template_draft


@pytest.fixture
def client():
    return TestClient(app)


def test_create_job_with_github_repo_url(client):
    payload = {
        "source_kind": "text",
        "source_value": "Microservice Architecture in Go",
        "video_path": "data/recordings/demo.mp4",
        "github_repo_url": "https://github.com/gin-gonic/gin",
        "options": {
            "formats": ["blog"],
        },
    }
    res = client.post("/api/jobs", json=payload)
    assert res.status_code == 201
    data = res.json()
    assert data["options"]["github_repo_url"] == "https://github.com/gin-gonic/gin"


def test_match_github_code_endpoint_missing_job(client):
    res = client.post(
        "/api/jobs/nonexistent_job_12345/github-code/match",
        json={"github_repo_url": "https://github.com/pallets/flask"},
    )
    assert res.status_code == 404


def test_match_github_code_endpoint_success(client, monkeypatch):
    job = create_job("topic", "Distributed Workflows in Python", options={})
    job_id = job["id"]

    # Seed mock draft
    initial_draft = {
        "title": "Distributed Workflows",
        "sections": [
            {
                "heading": "1. Building the Async Pipeline Worker",
                "content": "Workers execute tasks in parallel.",
                "code_snippet": {
                    "language": "python",
                    "code": "# synthetic placeholder",
                    "is_synthetic": True,
                },
            }
        ],
    }
    save_template_draft(
        job_id=job_id,
        format_type="blog",
        template_id="classic",
        draft_data=initial_draft,
        preview_html="<div>Placeholder</div>",
    )

    # Mock index_repository to return a real authentic block
    mock_indexed = {
        "repo_url": "https://github.com/my-org/pipeline-engine",
        "branch": "main",
        "owner": "my-org",
        "repo": "pipeline-engine",
        "blocks": [
            {
                "name": "PipelineWorker",
                "language": "python",
                "relative_path": "services/worker.py",
                "line_start": 40,
                "line_end": 65,
                "code": "class PipelineWorker:\n    def start(self): pass",
                "line_count": 25,
                "docstring": "Dispatches asynchronous jobs.",
            }
        ],
    }

    import shared.github_indexer
    monkeypatch.setattr(shared.github_indexer, "index_repository", lambda *args, **kwargs: mock_indexed)

    res = client.post(
        f"/api/jobs/{job_id}/github-code/match",
        json={"github_repo_url": "https://github.com/my-org/pipeline-engine", "template_id": "classic"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"
    assert data["matched_blocks_count"] == 1

    updated_sec = data["draft_data"]["sections"][0]
    cs = updated_sec["code_snippet"]
    assert cs["is_synthetic"] is False
    assert cs["symbol_name"] == "PipelineWorker"
    assert cs["filename"] == "services/worker.py"
    assert cs["github_url"] == "https://github.com/my-org/pipeline-engine/blob/main/services/worker.py#L40-L65"

    # Verify persisted draft
    saved = get_template_draft(job_id, "blog", "classic")
    assert saved["draft_data"]["sections"][0]["code_snippet"]["is_synthetic"] is False
