def test_collection_web_pages_and_form_create(client) -> None:
    home = client.get("/")
    assert home.status_code == 200
    assert "Your collection, at a glance." in home.text
    assert '<base href="/">' in home.text
    assert 'href="static/app.css?v=0.1.0"' in home.text
    stylesheet = client.get("/static/app.css")
    assert stylesheet.status_code == 200
    assert "--bg:" in stylesheet.text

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


def test_detail_editor_links_variant_to_main_item(client) -> None:
    types_response = client.get("/api/taxonomy/types")
    software = next(
        item_type
        for item_type in types_response.json()
        if item_type["code"] == "SOFTWARE" and item_type["parent_id"] is None
    )

    main_response = client.post(
        "/api/collection",
        json={"display_name": "Main Release", "item_type_id": software["id"]},
    )
    variant_response = client.post(
        "/api/collection",
        json={"display_name": "Cover Variant", "item_type_id": software["id"]},
    )
    main_entry = main_response.json()
    variant_entry = variant_response.json()

    edited = client.post(
        f"/collection/{main_entry['id']}/details",
        data={
            "display_name": "Main Release Renamed",
            "friendly_name": "Friendly Main",
            "item_type_id": software["id"],
            "publisher": "Test Publisher",
            "genre": "Action",
            "purchase_currency": "EUR",
        },
        follow_redirects=False,
    )
    assert edited.status_code == 303

    linked = client.post(
        f"/collection/{variant_entry['id']}/details",
        data={
            "display_name": "Cover Variant",
            "item_type_id": software["id"],
            "related_entry_id": main_entry["id"],
            "relationship_kind": "variant",
        },
        follow_redirects=False,
    )
    assert linked.status_code == 303

    variant_page = client.get(f"/collection/{variant_entry['id']}")
    assert "Variant of" in variant_page.text
    assert "Main Release Renamed" in variant_page.text
    main_page = client.get(f"/collection/{main_entry['id']}")
    assert "Linked copies and variants" in main_page.text
    assert "Cover Variant" in main_page.text


def test_audit_history_updates_date_and_filters(client) -> None:
    types_response = client.get("/api/taxonomy/types")
    software = next(
        item_type
        for item_type in types_response.json()
        if item_type["code"] == "SOFTWARE" and item_type["parent_id"] is None
    )
    created = client.post(
        "/api/collection",
        json={"display_name": "Audit Filter Test", "item_type_id": software["id"]},
    )
    entry_id = created.json()["id"]

    never_audited = client.get("/collection", params={"audit": "never"})
    assert "Audit Filter Test" in never_audited.text

    audit_response = client.post(
        f"/collection/{entry_id}/audit",
        data={"notes": "Box and inserts checked"},
        follow_redirects=False,
    )
    assert audit_response.status_code == 303

    recent = client.get("/collection", params={"audit": "recent"})
    assert "Audit Filter Test" in recent.text
    never_audited = client.get("/collection", params={"audit": "never"})
    assert "Audit Filter Test" not in never_audited.text

    detail = client.get(f"/collection/{entry_id}")
    assert "Box and inserts checked" in detail.text
    audit_history = client.get(f"/api/collection/{entry_id}/audits")
    assert audit_history.status_code == 200
    assert len(audit_history.json()) == 1


def test_catalogue_coverage_aggregates_children_without_cross_region_ownership(client) -> None:
    import os
    import uuid

    import psycopg

    regions = client.get("/api/taxonomy/regions").json()
    pal = next(region for region in regions if region["code"] == "PAL")
    ntsc_j = next(region for region in regions if region["code"] == "NTSC-J")
    root = client.post(
        "/api/taxonomy/systems",
        json={"name": "CI Catalogue Parent", "code": "CI-CAT-PARENT"},
    ).json()
    child = client.post(
        "/api/taxonomy/systems",
        json={
            "name": "CI Catalogue PAL",
            "code": "CI-CAT-PAL",
            "parent_id": root["id"],
            "region_id": pal["id"],
        },
    ).json()
    software = next(
        item_type
        for item_type in client.get("/api/taxonomy/types").json()
        if item_type["code"] == "SOFTWARE" and item_type["parent_id"] is None
    )

    release_owned = uuid.uuid4()
    release_wrong_region = uuid.uuid4()
    dsn = os.environ["SAVGTRACKER_DATABASE_URL"].replace(
        "postgresql+asyncpg://", "postgresql://", 1
    )
    with psycopg.connect(dsn) as connection:
        connection.execute(
            """
            INSERT INTO catalogue_releases (id, system_id, region_id, display_name)
            VALUES (%s, %s, %s, %s), (%s, %s, %s, %s)
            """,
            (
                release_owned,
                child["id"],
                pal["id"],
                "Owned PAL release",
                release_wrong_region,
                child["id"],
                pal["id"],
                "Unowned PAL release",
            ),
        )

    owned_entry = client.post(
        "/api/collection",
        json={
            "display_name": "Owned PAL copy",
            "item_type_id": software["id"],
            "system_id": child["id"],
            "region_id": pal["id"],
            "catalogue_release_id": str(release_owned),
        },
    )
    assert owned_entry.status_code == 201

    mismatched_entry = client.post(
        "/api/collection",
        json={
            "display_name": "Wrong-region copy",
            "item_type_id": software["id"],
            "system_id": child["id"],
            "region_id": ntsc_j["id"],
            "catalogue_release_id": str(release_wrong_region),
        },
    )
    assert mismatched_entry.status_code == 201

    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert "CI Catalogue Parent" in dashboard.text
    assert "CI Catalogue PAL" in dashboard.text
    assert "50.0%" in dashboard.text


def test_ingress_prefix_is_used_for_assets_links_and_redirects(client) -> None:
    prefix = "/api/hassio_ingress/test-token"
    headers = {"X-Ingress-Path": prefix}

    page = client.get("/", headers=headers)
    assert page.status_code == 200
    assert f'<base href="{prefix}/">' in page.text
    assert 'href="static/app.css?v=0.1.0"' in page.text
    stylesheet = client.get("/static/app.css", headers=headers)
    assert stylesheet.status_code == 200
    assert "--bg:" in stylesheet.text
    assert 'href="collection"' in page.text

    created = client.post(
        "/taxonomy/regions",
        headers=headers,
        data={"code": "CI-INGRESS", "name": "Ingress Test Region"},
        follow_redirects=False,
    )
    assert created.status_code == 303
    assert created.headers["location"] == f"{prefix}/taxonomy"
