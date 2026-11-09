"""Tests for topic grounding, search domain filtering, and prompt anti-drift constraints."""

import pytest
from fastapi.testclient import TestClient
from shared.queries_jobs import create_job, get_job
from shared.db import apply_migrations, connect
from shared import registry
import services.svc_blog.templates.classic
import services.svc_carousel.templates.classic
import services.svc_video.templates.explainer
from services.ingestion.main import app as ingestion_app
from services.ingestion.search import is_result_relevant, search


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM content_items;")
    conn.execute("DELETE FROM job_logs;")
    conn.execute("DELETE FROM jobs;")
    conn.commit()
    conn.close()
    yield


def test_is_result_relevant_filters_dictionaries():
    topic = "Defending Against Model Distillation"

    # Dictionary site should be rejected
    assert not is_result_relevant(
        topic,
        "DEFENDING | English meaning - Cambridge Dictionary",
        "DEFENDING definition: 1. present participle of defend 2. to protect someone...",
        "https://dictionary.cambridge.org/dictionary/english/defending"
    )

    # Merriam Webster should be rejected
    assert not is_result_relevant(
        topic,
        "Distillation Definition & Meaning - Merriam-Webster",
        "The meaning of DISTILLATION is the process of purifying a liquid by successive evaporation...",
        "https://www.merriam-webster.com/dictionary/distillation"
    )

    # Legitimate technical article should be accepted
    assert is_result_relevant(
        topic,
        "Strengthening our defenses against distillation attacks - Anthropic",
        "Learn how we evaluate and mitigate model distillation attacks against enterprise LLM architectures.",
        "https://www.anthropic.com/news/distillation-defenses"
    )


def test_ingestion_topic_preserves_topic_primacy():
    job = create_job("topic", "PostgreSQL Connection Pooling with PgBouncer", "Architecture")
    job_id = job["id"]

    client = TestClient(ingestion_app)
    resp = client.post("/ingest", json={"job_id": job_id})
    assert resp.status_code == 200

    updated_job = get_job(job_id)
    transcript = updated_job["transcript"]

    # Must start with explicit topic anchor
    assert "# PRIMARY TARGET TOPIC: PostgreSQL Connection Pooling with PgBouncer" in transcript
    assert "Topic Focus: Write an authoritative, technical, and comprehensive publication strictly and directly about 'PostgreSQL Connection Pooling with PgBouncer'." in transcript


def test_blog_templates_inject_topic_constraint():
    transcript = """# PRIMARY TARGET TOPIC: Kafka vs RabbitMQ Architecture
Topic Focus: Write an authoritative, technical, and comprehensive publication strictly and directly about 'Kafka vs RabbitMQ Architecture'.

## Verified Research & Technical Context
Comparison of distributed log brokers versus message queues.
"""
    classic_template = registry.create("blog_template", "classic")
    system, user = classic_template.build_prompt(transcript, opts={"topic": "Kafka vs RabbitMQ Architecture"})

    assert "TARGET TOPIC: Kafka vs RabbitMQ Architecture" in user
    assert "MANDATORY REQUIREMENT: The essay MUST be strictly and deeply focused on 'Kafka vs RabbitMQ Architecture'" in user


def test_carousel_templates_inject_topic_constraint():
    transcript = """# PRIMARY TARGET TOPIC: Autonomous Microservices Resilience
Topic Focus: Write an authoritative publication.
"""
    carousel_template = registry.create("carousel_template", "classic")
    system, user = carousel_template.build_prompt(transcript, opts={"channel": "instagram"})

    assert "TARGET TOPIC: Autonomous Microservices Resilience" in user
    assert "MANDATORY REQUIREMENT: The entire 5-slide carousel MUST be strictly and directly focused on 'Autonomous Microservices Resilience'" in user


def test_video_templates_inject_topic_constraint():
    transcript = """# PRIMARY TARGET TOPIC: Vector Database Sharding
Topic Focus: Explaining vector indexes at scale.
"""
    video_template = registry.create("video_template", "explainer")
    system, user = video_template.build_prompt(transcript, opts={})

    assert "TARGET TOPIC: Vector Database Sharding" in user
    assert "MANDATORY REQUIREMENT: The video script MUST be strictly and directly focused on explaining 'Vector Database Sharding'" in user
