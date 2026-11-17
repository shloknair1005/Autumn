"""Unit tests for SQLite configuration presets queries and migrations."""

import pytest
from shared.db import apply_migrations, connect
from shared.queries_presets import (
    create_preset,
    delete_preset,
    get_preset,
    get_preset_by_name,
    list_presets,
    set_default_preset,
    update_preset,
)


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM config_presets;")
    conn.commit()
    conn.close()
    yield


def test_create_and_get_preset():
    preset = create_preset(
        name="Custom Tech Workflow",
        description="Engineering focused blog and LinkedIn carousel",
        is_default=True,
        formats=["blog", "carousel"],
        templates={"blog": "how_to", "carousel": "classic"},
        target_channels=["linkedin"],
        image_method="code_rendered",
        include_infographics=True,
        brand_name="Tech Architecture",
        brand_handle="@techarch",
        brand_hashtags="#tech #architecture",
    )

    assert preset["id"].startswith("preset_")
    assert preset["name"] == "Custom Tech Workflow"
    assert preset["description"] == "Engineering focused blog and LinkedIn carousel"
    assert preset["is_default"] is True
    assert preset["formats"] == ["blog", "carousel"]
    assert preset["templates"] == {"blog": "how_to", "carousel": "classic"}
    assert preset["target_channels"] == ["linkedin"]
    assert preset["image_method"] == "code_rendered"
    assert preset["include_infographics"] is True
    assert preset["brand_name"] == "Tech Architecture"

    # Get by ID
    fetched = get_preset(preset["id"])
    assert fetched is not None
    assert fetched["name"] == "Custom Tech Workflow"

    # Get by name (case-insensitive)
    by_name = get_preset_by_name("custom tech workflow")
    assert by_name is not None
    assert by_name["id"] == preset["id"]


def test_list_presets_sorts_default_first():
    create_preset(name="Preset C", is_default=False)
    create_preset(name="Preset A", is_default=False)
    preset_b = create_preset(name="Preset B", is_default=True)

    all_presets = list_presets()
    assert len(all_presets) == 3
    # Default preset must be first
    assert all_presets[0]["name"] == "Preset B"
    assert all_presets[0]["is_default"] is True
    # Subsequent presets sorted alphabetically by name
    assert all_presets[1]["name"] == "Preset A"
    assert all_presets[2]["name"] == "Preset C"


def test_update_preset():
    preset = create_preset(name="Old Name", description="Old Desc")

    updated = update_preset(
        preset["id"],
        {
            "name": "New Name",
            "description": "New Desc",
            "formats": ["carousel"],
            "image_method": "ai",
            "include_infographics": False,
        },
    )

    assert updated is not None
    assert updated["name"] == "New Name"
    assert updated["description"] == "New Desc"
    assert updated["formats"] == ["carousel"]
    assert updated["image_method"] == "ai"
    assert updated["include_infographics"] is False


def test_set_default_preset_unsets_previous_default():
    p1 = create_preset(name="Preset 1", is_default=True)
    p2 = create_preset(name="Preset 2", is_default=False)

    assert get_preset(p1["id"])["is_default"] is True
    assert get_preset(p2["id"])["is_default"] is False

    set_default_preset(p2["id"])

    assert get_preset(p1["id"])["is_default"] is False
    assert get_preset(p2["id"])["is_default"] is True


def test_delete_preset():
    preset = create_preset(name="To Delete")
    assert get_preset(preset["id"]) is not None

    deleted = delete_preset(preset["id"])
    assert deleted is True
    assert get_preset(preset["id"]) is None

    # Deleting non-existent preset returns False
    assert delete_preset(preset["id"]) is False
