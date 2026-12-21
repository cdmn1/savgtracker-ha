from pathlib import Path


def test_native_barcode_close_message_has_required_external_bus_id() -> None:
    bridge = (
        Path(__file__).resolve().parents[1]
        / "app"
        / "static"
        / "ha_barcode_bridge.js"
    ).read_text(encoding="utf-8")
    assert "id: allocateMessageId()" in bridge
    assert "Date.now()" not in bridge


def test_collection_barcode_action_keeps_normal_navigation_to_auto_launch_scanner() -> None:
    app = (
        Path(__file__).resolve().parents[1]
        / "app"
        / "static"
        / "app.js"
    ).read_text(encoding="utf-8")
    assert 'document.querySelector("[data-barcode-launch]")' not in app
    assert "startNativeScan();" in app
    assert 'has("barcode")) startNativeScan();' in app


def test_parent_barcode_bridge_is_versioned_and_cache_busted() -> None:
    root = Path(__file__).resolve().parents[1]
    app = (root / "app" / "static" / "app.js").read_text(encoding="utf-8")
    bridge = (root / "app" / "static" / "ha_barcode_bridge.js").read_text(encoding="utf-8")

    assert 'const BARCODE_BRIDGE_VERSION = "0.1.40"' in app
    assert 'bridgeUrl.searchParams.set("v", BARCODE_BRIDGE_VERSION)' in app
    assert "window.parent.__savgTrackerBarcodeBridgeVersion !== BARCODE_BRIDGE_VERSION" in app
    assert 'const BRIDGE_VERSION = "0.1.40"' in bridge
    assert "window.__savgTrackerBarcodeBridgeVersion = BRIDGE_VERSION" in bridge
    assert "window.removeEventListener(\"message\", previous.messageHandler)" in bridge


def test_single_barcode_match_opens_item_directly_but_duplicates_keep_chooser() -> None:
    app = (
        Path(__file__).resolve().parents[1]
        / "app"
        / "static"
        / "app.js"
    ).read_text(encoding="utf-8")
    assert "if (payload.matches.length === 1)" in app
    assert 'const profileUrl = (entryId) => {' in app
    assert 'if (auditMode) url.searchParams.set("source", "barcode");' in app
    assert 'window.location.assign(profileUrl(payload.matches[0].id));' in app
    assert 'link.href = profileUrl(entry.id);' in app
    assert 'Choose the exact copy or variant:' in app
    assert "No item in your collection has this barcode." in app
