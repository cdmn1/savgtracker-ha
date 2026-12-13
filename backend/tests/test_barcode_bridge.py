from pathlib import Path


def test_android_barcode_bridge_uses_signed_32_bit_message_ids():
    bridge = (
        Path(__file__).parents[1]
        / "app"
        / "static"
        / "ha_barcode_bridge.js"
    ).read_text()

    assert "const allocateMessageId = () =>" in bridge
    assert "nextMessageId >= 2147483647 ? 1 : nextMessageId + 1" in bridge
    assert "id: allocateMessageId()" in bridge
    assert "Date.now()" not in bridge
