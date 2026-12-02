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
