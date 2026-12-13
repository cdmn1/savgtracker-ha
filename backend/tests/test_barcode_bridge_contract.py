from pathlib import Path


def test_native_barcode_close_message_has_required_external_bus_id() -> None:
    bridge = (
        Path(__file__).resolve().parents[1]
        / "app"
        / "static"
        / "ha_barcode_bridge.js"
    ).read_text(encoding="utf-8")
    assert 'const message = { id: Date.now(), type: "bar_code/close" };' in bridge


def test_collection_barcode_action_keeps_normal_navigation_to_auto_launch_scanner() -> None:
    app = (
        Path(__file__).resolve().parents[1]
        / "app"
        / "static"
        / "app.js"
    ).read_text(encoding="utf-8")
    assert 'document.querySelector("[data-barcode-launch]")' not in app
    assert "savgtracker-native-barcode-request" not in app
    assert "startNativeScan();" in app
    assert 'has("barcode")) startNativeScan();' in app
