from pathlib import Path


def test_native_barcode_close_message_has_required_external_bus_id() -> None:
    bridge = (
        Path(__file__).resolve().parents[1]
        / "app"
        / "static"
        / "ha_barcode_bridge.js"
    ).read_text(encoding="utf-8")
    assert 'const message = { id: Date.now(), type: "bar_code/close" };' in bridge


def test_collection_barcode_action_preloads_bridge_before_direct_launch() -> None:
    app = (
        Path(__file__).resolve().parents[1]
        / "app"
        / "static"
        / "app.js"
    ).read_text(encoding="utf-8")
    assert 'script.src = new URL("static/ha_barcode_bridge.js", document.baseURI).href;' in app
    assert 'setStatus("Preparing the Home Assistant scanner…");' in app
    assert 'setLaunchEnabled(false);' in app
    assert 'setStatus("Scanner ready. Tap Scan barcode to open the camera.");' in app
    assert "loading.then(() => {" in app
    assert "if (!bridgeReady) {" in app
    assert "if (!bridgeReady) {" in app
    assert "typeof window.parent.__savgTrackerStartBarcodeScan !== \"function\"" in app
    assert "window.parent.__savgTrackerStartBarcodeScan(window)" in app
