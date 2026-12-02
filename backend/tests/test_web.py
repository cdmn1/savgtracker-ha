def test_collection_web_pages_and_form_create(client) -> None:
    home = client.get("/")
    assert home.status_code == 200
    assert "Collection overview" in home.text

    add_page = client.get("/collection/new")
    assert add_page.status_code == 200
    assert "Add a physical item" in add_page.text

    types_response = client.get("/api/taxonomy/types")
    software = next(
        item_type
        for item_type in types_response.json()
        if item_type["code"] == "SOFTWARE" and item_type["parent_id"] is None
    )
    created = client.post(
        "/collection",
        data={
            "display_name": "Web UI Test Release",
            "item_type_id": software["id"],
            "pricecharting_status": "na",
            "purchase_currency": "EUR",
        },
        follow_redirects=False,
    )
    assert created.status_code == 303
    detail = client.get(created.headers["location"])
    assert detail.status_code == 200
    assert "Web UI Test Release" in detail.text
    assert "Physical contents" in detail.text


def test_taxonomy_manager_can_rename_and_deactivate_values(client) -> None:
    page = client.get("/taxonomy")
    assert page.status_code == 200
    assert "Taxonomy manager" in page.text

    created = client.post(
        "/taxonomy/regions",
        data={"code": "CI-WEB", "name": "CI Web Region", "sort_order": "90"},
        follow_redirects=False,
    )
    assert created.status_code == 303

    all_regions = client.get("/api/taxonomy/regions", params={"active_only": "false"})
    region = next(item for item in all_regions.json() if item["code"] == "CI-WEB")
    updated = client.post(
        f"/taxonomy/regions/{region['id']}/update",
        data={
            "code": "CI-WEB",
            "name": "Renamed CI Region",
            "sort_order": "91",
        },
        follow_redirects=False,
    )
    assert updated.status_code == 303

    active_regions = client.get("/api/taxonomy/regions")
    assert "CI-WEB" not in {item["code"] for item in active_regions.json()}
    all_regions = client.get("/api/taxonomy/regions", params={"active_only": "false"})
    renamed = next(item for item in all_regions.json() if item["code"] == "CI-WEB")
    assert renamed["name"] == "Renamed CI Region"
    assert renamed["is_active"] is False
