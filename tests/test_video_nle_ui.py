"""Verification suite for DaVinci-Style Multi-Track NLE Video Studio Redesign (Phases 93-95)."""

from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
HTML_PATH = ROOT / "services" / "gateway" / "static" / "index.html"
CSS_PATH = ROOT / "services" / "gateway" / "static" / "video_studio.css"
JS_PATH = ROOT / "services" / "gateway" / "static" / "video_studio.js"


def test_nle_three_pane_and_tabbed_inspector_structure():
    html = HTML_PATH.read_text(encoding="utf-8")
    for token in [
        "nle-workspace-shell",
        "nle-top-grid",
        "nle-media-pool-list",
        "nle-monitor-pane",
        "nle-inspector-pane",
        "nle-inspector-tabs",
        'data-nle-tab="cue"',
        'data-nle-tab="pro"',
        'data-nle-tab="audio"',
        "nle-timeline-dock",
    ]:
        assert token in html, f"Missing NLE layout token: {token}"


def test_nle_four_track_timeline_and_colors():
    html = HTML_PATH.read_text(encoding="utf-8")
    css = CSS_PATH.read_text(encoding="utf-8")
    js = JS_PATH.read_text(encoding="utf-8")

    for track_id in [
        "nle-timecode-ruler",
        "nle-captions-track",
        "nle-captions-blocks",
        "video-timeline-cues",
        "nle-video-track",
        "video-waveform-canvas",
        "video-playhead",
    ]:
        assert track_id in html, f"Missing timeline track ID: {track_id}"

    assert "#EA4300" in css
    assert "#e5d5b5" in css
    assert "#ef4444" in css
    assert "renderNleRuler" in js
    assert "renderV3CaptionsTrack" in js
    assert "renderV1VideoTrack" in js
    assert "renderMediaPool" in js


def test_legacy_controls_preserved():
    html = HTML_PATH.read_text(encoding="utf-8")
    for legacy_id in [
        "btnProReelPreset",
        "captionStyleSelect",
        "chkDynamicSplit",
        "chkSmartZoom",
        "chkStudioSound",
        "chkHookEnabled",
        "cleanupToggle",
        "cleanupSoftFillers",
        "cleanupThreshold",
        "cleanupSavedBadge",
        "chk-burn-subtitles",
        "chk-enable-sfx",
        "btn-auto-crop-video",
        "btn-export-video",
    ]:
        assert legacy_id in html, f"Missing preserved control ID: {legacy_id}"
