from pathlib import Path


def test_native_barcode_close_message_has_required_external_bus_id() -> None:
    bridge = (
        Path(__file__).resolve().parents[1]
        / "app"
        / "static"
        / "ha_barcode_bridge.js"
    ).read_text(encoding="utf-8")
    assert 'const message = { id: Date.now(), type: "bar_code/close" };' in bridge


def test_collection_barcode_action_uses_top_level_message_bridge() -> None:
    app = (
        Path(__file__).resolve().parents[1]
        / "app"
        / "static"
        / "app.js"
    ).read_text(encoding="utf-8")
    bridge = (
        Path(__file__).resolve().parents[1]
        / "app"
        / "static"
        / "ha_barcode_bridge.js"
    ).read_text(encoding="utf-8")
    assert 'script.src = new URL("static/ha_barcode_bridge.js", document.baseURI).href;' in app
    assert 'setStatus("Preparing the Home Assistant scanner…");' in app
    assert "let bridgeReady = false;" in app
    assert "setLaunchEnabled(false)" not in app
    assert "launchLink.style.pointerEvents = enabled ? \"\" : \"none\"" not in app
    assert (
        'window.parent.postMessage(\n'
        '        { type: "savgtracker-native-barcode-request" }' in app
    )
    assert 'window.addEventListener("message"' in bridge
    assert 'event.data?.type !== "savgtracker-native-barcode-request"' in bridge
    assert "startBarcodeScan(event.source);" in bridge
    assert "window.parent.__savgTrackerStartBarcodeScan(window)" not in app
    assert 'window.location.assign(launchLink.href);' in app
