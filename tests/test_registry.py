"""Unit tests for the strategy registry."""

import pytest
from shared import registry


@pytest.fixture(autouse=True)
def preserve_registry():
    """Save and restore registry state so unit tests do not wipe global registrations."""
    import copy
    saved = copy.deepcopy(registry._REGISTRY)
    registry.clear()
    yield
    registry._REGISTRY = saved


def test_register_and_list():
    @registry.register("platform", "mastodon")
    class MastodonAdapter:
        pass

    @registry.register("platform", "linkedin")
    class LinkedInAdapter:
        pass

    platforms = registry.list("platform")
    assert "mastodon" in platforms
    assert "linkedin" in platforms
    assert len(platforms) == 2


def test_create_instance():
    @registry.register("formatter", "markdown")
    class MarkdownFormatter:
        def __init__(self, prefix: str = ""):
            self.prefix = prefix

    instance = registry.create("formatter", "markdown", prefix="## ")
    assert isinstance(instance, MarkdownFormatter)
    assert instance.prefix == "## "


def test_unknown_key_raises_key_error():
    with pytest.raises(KeyError) as exc_info:
        registry.create("platform", "non_existent")

    assert "Unknown registry key 'non_existent'" in str(exc_info.value)
    assert "platform" in str(exc_info.value)
