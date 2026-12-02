from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_seeded_regions_are_available() -> None:
    response = client.get("/api/taxonomy/regions")

    assert response.status_code == 200
    assert {region["code"] for region in response.json()} >= {"PAL", "NTSC-J", "NTSC-U"}


def test_seeded_item_types_include_software_and_hardware() -> None:
    response = client.get("/api/taxonomy/types")

    assert response.status_code == 200
    root_types = {
        item_type["code"]
        for item_type in response.json()
        if item_type["parent_id"] is None
    }
    assert root_types >= {
        "SOFTWARE",
        "HARDWARE",
    }
