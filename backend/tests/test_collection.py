def test_collection_copy_contents_and_tracking_are_independent(client) -> None:
    types_response = client.get("/api/taxonomy/types")
    software = next(
        item_type
        for item_type in types_response.json()
        if item_type["code"] == "SOFTWARE" and item_type["parent_id"] is None
    )

    create_response = client.post(
        "/api/collection",
        json={
            "display_name": "CI Test Game",
            "friendly_name": "CI Friendly Game",
            "item_type_id": software["id"],
            "pricecharting_status": "yes",
            "pricecharting_url": "https://www.pricecharting.com/game/test",
        },
    )
    assert create_response.status_code == 201
    entry = create_response.json()
    assert len(entry["contents"]) == 8
    assert {content["status"] for content in entry["contents"]} == {"na"}

    update_contents = client.patch(
        f"/api/collection/{entry['id']}/contents",
        json=[
            {"component_key": "box", "status": "yes"},
            {
                "component_key": "registration_card",
                "status": "yes",
                "description": "Portuguese registration insert",
            },
        ],
    )
    assert update_contents.status_code == 200

    mark_card_missing = client.patch(
        f"/api/collection/{entry['id']}/contents",
        json=[{"component_key": "registration_card", "status": "no"}],
    )
    assert mark_card_missing.status_code == 200
    card = next(
        content
        for content in mark_card_missing.json()["contents"]
        if content["component_key"] == "registration_card"
    )
    assert card["status"] == "no"
    assert card["description"] == "Portuguese registration insert"

    mark_untracked = client.patch(
        f"/api/collection/{entry['id']}",
        json={"pricecharting_status": "no"},
    )
    assert mark_untracked.status_code == 200
    assert mark_untracked.json()["pricecharting_url"] == (
        "https://www.pricecharting.com/game/test"
    )

    search_response = client.get("/api/collection", params={"search": "Friendly Game"})
    assert search_response.status_code == 200
    assert len(search_response.json()) == 1
