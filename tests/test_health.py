"""Health check tests for all eight microservices."""

import pytest
from fastapi.testclient import TestClient

from services.gateway.main import app as gateway_app
from services.orchestrator.main import app as orchestrator_app
from services.ingestion.main import app as ingestion_app
from services.svc_blog.main import app as svc_blog_app
from services.svc_carousel.main import app as svc_carousel_app
from services.svc_video.main import app as svc_video_app
from services.scheduler.main import app as scheduler_app
from services.publisher.main import app as publisher_app
from services.svc_images.main import app as svc_images_app


SERVICES = [
    ("gateway", gateway_app),
    ("orchestrator", orchestrator_app),
    ("ingestion", ingestion_app),
    ("svc-blog", svc_blog_app),
    ("svc-carousel", svc_carousel_app),
    ("svc-video", svc_video_app),
    ("scheduler", scheduler_app),
    ("publisher", publisher_app),
    ("svc-images", svc_images_app),
]


@pytest.mark.parametrize("expected_name, app", SERVICES)
def test_service_health(expected_name, app):
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data.get("ok") is True
    assert data.get("service") == expected_name


def test_gateway_static_index():
    client = TestClient(gateway_app)
    response = client.get("/")
    assert response.status_code == 200
    assert "Autumn" in response.text
