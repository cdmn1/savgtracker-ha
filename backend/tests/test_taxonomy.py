def test_seeded_regions_are_available(client) -> None:
    response = client.get("/api/taxonomy/regions")

    assert response.status_code == 200
    assert {region["code"] for region in response.json()} >= {"PAL", "NTSC-J", "NTSC-U"}


def test_seeded_item_types_include_software_and_hardware(client) -> None:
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


def test_system_hierarchy_rejects_cycles(client) -> None:
    root_response = client.post(
        "/api/taxonomy/systems",
        json={"name": "CI Test Root", "code": "CI-ROOT"},
    )
    assert root_response.status_code == 201
    root = root_response.json()

    child_response = client.post(
        "/api/taxonomy/systems",
        json={
            "name": "CI Test Child",
            "code": "CI-CHILD",
            "parent_id": root["id"],
        },
    )
    assert child_response.status_code == 201
    child = child_response.json()

    cycle_response = client.patch(
        f"/api/taxonomy/systems/{root['id']}",
        json={"parent_id": child["id"]},
    )
    assert cycle_response.status_code == 409
