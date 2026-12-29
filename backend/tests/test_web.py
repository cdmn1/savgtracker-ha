def test_homepage_recent_additions_use_creation_time_not_item_number(client) -> None:
    software = next(
        item_type
        for item_type in client.get("/api/taxonomy/types").json()
        if item_type["code"] == "SOFTWARE" and item_type["parent_id"] is None
    )
    older = client.post(
        "/collection",
        data={
            "display_name": "Older high-number item",
            "entry_number": "900000",
            "item_type_id": software["id"],
            "pricecharting_status": "na",
        },
        follow_redirects=False,
    )
    newer = client.post(
        "/collection",
        data={
            "display_name": "Newer low-number item",
            "entry_number": "899999",
            "item_type_id": software["id"],
            "pricecharting_status": "na",
        },
        follow_redirects=False,
    )
    assert older.status_code == 303
    assert newer.status_code == 303

    homepage = client.get("/")
    assert homepage.status_code == 200
    assert homepage.text.index("Newer low-number item") < homepage.text.index(
        "Older high-number item"
    )


def test_collection_search_uses_hash_prefix_for_item_id(client) -> None:
    software = next(
        item_type
        for item_type in client.get("/api/taxonomy/types").json()
        if item_type["code"] == "SOFTWARE" and item_type["parent_id"] is None
    )
    first = client.post(
        "/api/collection",
        json={"display_name": "Searchable First Title", "item_type_id": software["id"]},
    )
    second = client.post(
        "/api/collection",
        json={"display_name": "Searchable Second Title", "item_type_id": software["id"]},
    )
    assert first.status_code == 201
    assert second.status_code == 201
    first_item_id = first.json()["entry_number"]

    by_item_id = client.get("/collection", params={"q": f"#{first_item_id}"})
    assert by_item_id.status_code == 200
    assert "Searchable First Title" in by_item_id.text
    assert "Searchable Second Title" not in by_item_id.text

    by_title = client.get("/collection", params={"q": "Searchable Second"})
    assert "Searchable Second Title" in by_title.text
    assert "Searchable First Title" not in by_title.text

    invalid_item_id = client.get("/collection", params={"q": "#not-a-number"})
    assert "Searchable First Title" not in invalid_item_id.text
    assert "Searchable Second Title" not in invalid_item_id.text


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
    assert "Condition and physical contents" in detail.text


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
    import re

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
    assert re.search(r"Last audited: <strong>\d{4}-\d{2}-\d{2}</strong>", detail.text)
    assert not re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", detail.text)
    audit_history = client.get(f"/api/collection/{entry_id}/audits")
    assert audit_history.status_code == 200
    assert len(audit_history.json()) == 1




def test_barcode_assisted_audit_dashboard_and_quick_profile(client) -> None:
    software = next(
        item_type
        for item_type in client.get("/api/taxonomy/types").json()
        if item_type["code"] == "SOFTWARE" and item_type["parent_id"] is None
    )
    created = client.post(
        "/api/collection",
        json={
            "display_name": "Barcode Audit Copy",
            "item_type_id": software["id"],
            "barcode": "5901234123457",
            "condition": "Mint",
        },
    )
    assert created.status_code == 201
    entry_id = created.json()["id"]

    dashboard = client.get("/audits")
    assert dashboard.status_code == 200
    assert "Audit your collection." in dashboard.text
    assert "TOTAL PHYSICAL ITEMS" in dashboard.text
    assert "AUDITED TODAY" in dashboard.text
    assert "NEVER AUDITED" in dashboard.text
    assert "OVER 6 MONTHS" in dashboard.text
    assert 'href="collection/barcode-scan?mode=audit"' in dashboard.text

    unique_scan = client.get(
        "/collection/barcode-scan",
        params={"mode": "audit", "barcode": "5901234123457"},
        follow_redirects=False,
    )
    assert unique_scan.status_code == 303
    assert unique_scan.headers["location"] == f"/audits/{entry_id}?source=barcode"

    profile = client.get(f"/audits/{entry_id}", params={"source": "barcode"})
    assert profile.status_code == 200
    assert "Barcode Audit Copy" in profile.text
    assert "LAST AUDIT" in profile.text
    assert "Never audited" in profile.text
    assert "Record audit today" in profile.text
    assert 'name="notes" value="Audited via barcode scan"' in profile.text
    assert "This records the audit date only" in profile.text
    assert "Condition and physical contents" in profile.text
    assert "Mint" in profile.text
    assert "Edit item details" not in profile.text

    recorded = client.post(
        f"/collection/{entry_id}/audit",
        data={"return_to": "audits", "notes": "Audited via barcode scan"},
        follow_redirects=False,
    )
    assert recorded.status_code == 303
    assert recorded.headers["location"] == f"/audits/{entry_id}"

    updated_profile = client.get(f"/audits/{entry_id}")
    assert "Never audited" not in updated_profile.text
    assert "Record audit today" in updated_profile.text
    audit_history = client.get(f"/api/collection/{entry_id}/audits")
    assert audit_history.status_code == 200
    assert len(audit_history.json()) == 1
    assert audit_history.json()[0]["notes"] == "Audited via barcode scan"

    entry_after_audit = client.get(f"/api/collection/{entry_id}").json()
    assert entry_after_audit["condition"] == "Mint"
    assert {content["status"] for content in entry_after_audit["contents"]} == {"na"}

    second_copy = client.post(
        "/api/collection",
        json={
            "display_name": "Barcode Audit Duplicate",
            "item_type_id": software["id"],
            "barcode": "5901234123457",
        },
    )
    assert second_copy.status_code == 201
    multiple_scan = client.get(
        "/collection/barcode-scan",
        params={"mode": "audit", "barcode": "5901234123457"},
    )
    assert multiple_scan.status_code == 200
    assert f'href="audits/{entry_id}"' in multiple_scan.text
    assert f'href="audits/{second_copy.json()["id"]}"' in multiple_scan.text

    no_match = client.get(
        "/collection/barcode-scan",
        params={"mode": "audit", "barcode": "999999999999"},
    )
    assert no_match.status_code == 200
    assert "No item in your collection has this barcode." in no_match.text
    assert "Add a new item with this barcode" in no_match.text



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



def test_vgcollect_provider_can_be_disabled_in_configuration(client, monkeypatch) -> None:
    import os

    import psycopg

    dsn = os.environ["SAVGTRACKER_DATABASE_URL"].replace(
        "postgresql+asyncpg://", "postgresql://", 1
    )
    with psycopg.connect(dsn) as connection:
        connection.execute(
            "UPDATE source_providers SET is_enabled = FALSE WHERE code = 'vgcollect'"
        )

    async def should_not_fetch(_url: str):
        raise AssertionError("disabled provider must not be fetched")

    monkeypatch.setattr("app.web.fetch_vgcollect_item", should_not_fetch)
    page = client.get("/collection/import")
    assert page.status_code == 200
    assert "VGCollect link import is disabled in provider configuration" in page.text

    response = client.post(
        "/collection/import/preview",
        data={"source_url": "https://www.vgcollect.com/item/79298"},
    )
    assert response.status_code == 403
    assert "VGCollect link import is disabled in provider configuration" in response.text


def test_vgcollect_link_import_requires_preview_and_confirmation(
    client, monkeypatch, tmp_path
) -> None:
    import os

    import psycopg

    dsn = os.environ["SAVGTRACKER_DATABASE_URL"].replace(
        "postgresql+asyncpg://", "postgresql://", 1
    )
    with psycopg.connect(dsn) as connection:
        connection.execute(
            "UPDATE source_providers SET is_enabled = TRUE WHERE code = 'vgcollect'"
        )
    async def fake_fetch(_url: str) -> dict[str, str | None]:
        return {
            "source_url": "https://www.vgcollect.com/item/79298",
            "source_record_key": "79298",
            "display_name": "Syndicate - Sega Mega CD [EU]",
            "description": "European release",
            "image_url": "https://cdn.example/cover.jpg",
            "product_code": "T-88065-50",
            "barcode": "3455192256440",
            "release_year": "1994",
            "publisher": "Virgin",
            "genre": "Strategy",
        }

    monkeypatch.setattr("app.web.fetch_vgcollect_item", fake_fetch)
    monkeypatch.setattr("app.web.settings.artwork_dir", str(tmp_path))

    async def fake_cache(_url: str) -> str:
        return "a" * 32 + ".jpg"

    monkeypatch.setattr("app.web.cache_cover_image", fake_cache)
    page = client.get("/collection/import")
    assert page.status_code == 200
    assert "Add by link" in page.text
    assert 'id="vgcollect-fetch-button"' in page.text
    assert "Fetch preview" in page.text
    assert 'id="vgcollect-fetch-status"' in page.text
    assert "Fetching information from VGCollect" in page.text
    assert '<button class="button" type="submit" disabled' not in page.text

    preview = client.post(
        "/collection/import/preview",
        data={"source_url": "https://www.vgcollect.com/item/79298"},
    )
    assert preview.status_code == 200
    assert "Syndicate - Sega Mega CD [EU]" in preview.text
    assert "Nothing has been saved yet" in preview.text
    assert 'name="genre" value="Strategy"' in preview.text
    assert 'name="publisher" value="Virgin"' in preview.text

    software = next(
        item_type
        for item_type in client.get("/api/taxonomy/types").json()
        if item_type["code"] == "SOFTWARE" and item_type["parent_id"] is None
    )
    confirmed = client.post(
        "/collection/import/confirm",
        data={
            "source_url": "https://www.vgcollect.com/item/79298",
            "display_name": "Syndicate - Sega Mega CD [EU]",
            "item_type_id": software["id"],
            "release_year": "1994",
            "product_code": "T-88065-50",
            "barcode": "3455192256440",
            "publisher": "Virgin",
            "genre": "Strategy",
            "description": "European release",
            "image_url": "https://cdn.example/cover.jpg",
        },
        follow_redirects=False,
    )
    assert confirmed.status_code == 303
    detail = client.get(confirmed.headers["location"])
    assert detail.status_code == 200
    assert "VGCollect — original item page" in detail.text
    assert "artwork/" + ("a" * 32) + ".jpg" in detail.text
    assert "https://cdn.example/cover.jpg" not in detail.text
    assert "T-88065-50" in detail.text
    assert "Strategy" in detail.text
    assert "Virgin" in detail.text
    assert detail.text.count('<img src="artwork/') == 1
    entry_id = confirmed.headers["location"].rsplit("/", 1)[-1]

    # Uploading manual artwork replaces the VGCollect asset rather than adding a second image.
    manual_png = bytes.fromhex("89504e470d0a1a0a") + b"manual-cover"
    uploaded = client.post(
        f"/collection/{entry_id}/artwork/upload",
        files={"artwork": ("manual.png", manual_png, "image/png")},
        follow_redirects=False,
    )
    assert uploaded.status_code == 303
    import os

    import psycopg

    dsn = os.environ["SAVGTRACKER_DATABASE_URL"].replace(
        "postgresql+asyncpg://", "postgresql://", 1
    )

    # Simulate a legacy duplicate VGCollect row: only the manually selected cover is shown.
    with psycopg.connect(dsn) as connection:
        connection.execute("""
            INSERT INTO entry_assets (
                collection_entry_id, asset_kind, url, local_path,
                alt_text, source_provider_id
            )
            VALUES (
                %s, 'cover', %s, %s, %s,
                (SELECT id FROM source_providers WHERE code = 'vgcollect')
            )
        """, (
            entry_id,
            "https://cdn.example/duplicate.jpg",
            "c" * 32 + ".jpg",
            "Legacy VGCollect cover",
        ))
    detail = client.get(f"/collection/{entry_id}")
    assert detail.status_code == 200
    assert detail.text.count('<img src="artwork/') == 1
    assert "Manual artwork" in detail.text
    assert "Remove artwork" in detail.text
    assert "Remove manual artwork" not in detail.text

    # Removing the selected artwork removes the manual image completely.
    removed = client.post(f"/collection/{entry_id}/artwork/remove", follow_redirects=False)
    assert removed.status_code == 303
    detail = client.get(f"/collection/{entry_id}")
    assert 'src="artwork/' not in detail.text
    assert "Remove artwork" not in detail.text

    # The same remove action also removes a VGCollect-sourced cover.
    with psycopg.connect(dsn) as connection:
        connection.execute("""
            INSERT INTO entry_assets (
                collection_entry_id, asset_kind, url, local_path,
                alt_text, source_provider_id
            )
            VALUES (
                %s, 'cover', %s, %s, %s,
                (SELECT id FROM source_providers WHERE code = 'vgcollect')
            )
        """, (entry_id, "https://cdn.example/cover.jpg", "b" * 32 + ".jpg", "VGCollect cover"))
    detail = client.get(f"/collection/{entry_id}")
    assert detail.text.count('<img src="artwork/') == 1
    removed = client.post(f"/collection/{entry_id}/artwork/remove", follow_redirects=False)
    assert removed.status_code == 303
    detail = client.get(f"/collection/{entry_id}")
    assert 'src="artwork/' not in detail.text


def test_vgcollect_link_import_rejects_non_vgcollect_url(client) -> None:
    response = client.post(
        "/collection/import/preview",
        data={"source_url": "https://example.com/item/79297"},
    )
    assert response.status_code == 400
    assert "Only direct HTTPS links to individual VGCollect item pages" in response.text


def test_collection_entry_can_be_deleted_and_main_with_linked_variant_is_protected(client) -> None:
    software = next(
        item_type
        for item_type in client.get("/api/taxonomy/types").json()
        if item_type["code"] == "SOFTWARE" and item_type["parent_id"] is None
    )
    main = client.post(
        "/api/collection",
        json={"display_name": "Delete protection main", "item_type_id": software["id"]},
    ).json()
    child = client.post(
        "/api/collection",
        json={"display_name": "Delete protection variant", "item_type_id": software["id"]},
    ).json()

    linked = client.post(
        f"/collection/{child['id']}/details",
        data={
            "display_name": "Delete protection variant",
            "item_type_id": software["id"],
            "related_entry_id": main["id"],
            "relationship_kind": "variant",
        },
        follow_redirects=False,
    )
    assert linked.status_code == 303

    blocked = client.post(f"/collection/{main['id']}/delete", follow_redirects=False)
    assert blocked.status_code == 409
    assert "Unlink or reassign" in blocked.json()["detail"]

    deleted_child = client.post(f"/collection/{child['id']}/delete", follow_redirects=False)
    assert deleted_child.status_code == 303
    assert deleted_child.headers["location"] == "/collection"
    assert client.get(f"/collection/{child['id']}").status_code == 404

    deleted_main = client.post(f"/collection/{main['id']}/delete", follow_redirects=False)
    assert deleted_main.status_code == 303
    assert client.get(f"/collection/{main['id']}").status_code == 404



def test_item_numbers_are_manual_unique_editable_and_condition_is_per_copy(client) -> None:
    software = next(
        item_type
        for item_type in client.get("/api/taxonomy/types").json()
        if item_type["code"] == "SOFTWARE" and item_type["parent_id"] is None
    )
    created = client.post(
        "/collection",
        data={
            "entry_number": "987654",
            "display_name": "Flexible Number Test",
            "item_type_id": software["id"],
            "condition": "Mint",
            "purchase_currency": "EUR",
        },
        follow_redirects=False,
    )
    assert created.status_code == 303
    detail = client.get(created.headers["location"])
    assert "Mint" in detail.text
    assert "987654" in detail.text

    duplicate = client.post(
        "/collection",
        data={
            "entry_number": "987654",
            "display_name": "Duplicate Number Test",
            "item_type_id": software["id"],
        },
        follow_redirects=False,
    )
    assert duplicate.status_code == 400
    assert "already in use" in duplicate.text

    entry_id = created.headers["location"].rsplit("/", 1)[-1]
    edited = client.post(
        f"/collection/{entry_id}/details",
        data={
            "entry_number": "987655",
            "display_name": "Flexible Number Test",
            "item_type_id": software["id"],
            "condition": "Very good",
        },
        follow_redirects=False,
    )
    assert edited.status_code == 303
    detail = client.get(f"/collection/{entry_id}")
    assert "#987655" in detail.text
    assert "Very good" in detail.text

    reused = client.post(
        "/collection",
        data={
            "entry_number": "987654",
            "display_name": "Reused Number Test",
            "item_type_id": software["id"],
        },
        follow_redirects=False,
    )
    assert reused.status_code == 303


def test_backup_manager_page_is_available(client, monkeypatch, tmp_path) -> None:
    from types import SimpleNamespace

    monkeypatch.setattr(
        "app.services.backups.get_settings",
        lambda: SimpleNamespace(
            backup_dir=str(tmp_path / "backups"),
            artwork_dir=str(tmp_path / "artwork"),
            export_dir=str(tmp_path / "exports"),
            backup_retention=10,
        ),
    )
    page = client.get("/backups")
    assert page.status_code == 200
    assert "Backup history" in page.text
    assert "Create backup now" in page.text
    assert "Compressed PostgreSQL" in page.text


def test_manual_item_can_be_linked_to_exact_vgcollect_release_without_overwriting_personal_data(
    client, monkeypatch
) -> None:
    import os

    import psycopg

    dsn = os.environ["SAVGTRACKER_DATABASE_URL"].replace(
        "postgresql+asyncpg://", "postgresql://", 1
    )
    with psycopg.connect(dsn) as connection:
        connection.execute(
            "UPDATE source_providers SET is_enabled = TRUE WHERE code = 'vgcollect'"
        )

    async def fake_fetch(url: str) -> dict[str, str | None]:
        return {
            "source_url": url,
            "source_record_key": url.rsplit("/", 1)[-1],
            "display_name": "Syndicate - Sega Mega CD [EU]",
            "description": "European release",
            "image_url": None,
            "system_name": "Sega Mega-CD",
            "region_code": "PAL",
            "product_code": "T-88065-50",
            "barcode": "3455192256440",
            "release_year": "1994",
            "publisher": "Virgin",
        }

    monkeypatch.setattr("app.web.fetch_vgcollect_item", fake_fetch)
    software = next(
        item_type
        for item_type in client.get("/api/taxonomy/types").json()
        if item_type["code"] == "SOFTWARE" and item_type["parent_id"] is None
    )
    created = client.post(
        "/collection",
        data={
            "entry_number": "765432",
            "display_name": "My manually entered Syndicate",
            "item_type_id": software["id"],
            "condition": "Mint",
            "purchase_price": "12.50",
            "purchase_currency": "EUR",
            "vendor": "Local shop",
            "comments": "My personal copy",
        },
        follow_redirects=False,
    )
    assert created.status_code == 303
    entry_url = created.headers["location"]
    entry_id = entry_url.rsplit("/", 1)[-1]

    detail = client.get(entry_url)
    assert "Link to VGCollect" in detail.text
    assert detail.text.index("Item comments") < detail.text.index("Link to VGCollect")
    assert "Condition and physical contents" in detail.text
    assert "Mint" in detail.text
    assert 'id="vgcollect-link-form"' in detail.text
    assert 'id="vgcollect-link-fetch-button"' in detail.text
    assert 'id="vgcollect-link-fetch-status"' in detail.text
    assert "Fetching information from VGCollect" in detail.text
    assert "up to 90 seconds" in detail.text
    assert 'class="loading-spinner"' in detail.text
    assert "Change VGCollect link" not in detail.text
    assert "Remove VGCollect link" not in detail.text

    preview = client.post(
        f"/collection/{entry_id}/link-vgcollect/preview",
        data={"source_url": "https://www.vgcollect.com/item/79299"},
    )
    assert preview.status_code == 200
    assert "Syndicate - Sega Mega CD [EU]" in preview.text
    assert "Confirm this is the exact release" in preview.text
    assert "Nothing has been changed" in preview.text

    confirmed = client.post(
        f"/collection/{entry_id}/link-vgcollect/confirm",
        data={
            "source_url": "https://www.vgcollect.com/item/79299",
            "confirm_exact_release": "on",
        },
        follow_redirects=False,
    )
    assert confirmed.status_code == 200
    assert "Review VGCollect changes" in confirmed.text
    assert "Nothing has been changed" in confirmed.text
    assert "Syndicate - Sega Mega CD [EU]" in confirmed.text
    assert "Update Release year" in confirmed.text
    assert "VGCollect — original item page" not in confirmed.text

    linked_detail = client.get(entry_url)
    assert "Change VGCollect link" in linked_detail.text
    assert "Remove VGCollect link" in linked_detail.text
    assert "Link to VGCollect" not in linked_detail.text
    assert "Mint" in linked_detail.text
    assert "€12.50" in linked_detail.text
    assert "Local shop" in linked_detail.text
    assert "My personal copy" in linked_detail.text
    assert "#765432" in linked_detail.text

    # A replacement is fetched and explicitly confirmed before the old link is replaced.
    replacement_preview = client.post(
        f"/collection/{entry_id}/link-vgcollect/preview",
        data={
            "source_url": "https://www.vgcollect.com/item/79300",
            "replace_existing": "on",
        },
    )
    assert replacement_preview.status_code == 200
    assert "replace the existing VGCollect association" in replacement_preview.text
    replaced = client.post(
        f"/collection/{entry_id}/link-vgcollect/confirm",
        data={
            "source_url": "https://www.vgcollect.com/item/79300",
            "replace_existing": "on",
            "confirm_exact_release": "on",
        },
        follow_redirects=False,
    )
    assert replaced.status_code == 200
    assert "Review VGCollect changes" in replaced.text
    assert "Nothing has been changed" in replaced.text
    with psycopg.connect(dsn) as connection:
        saved_links = connection.execute(
            """SELECT source_url FROM entry_source_records
               WHERE source_url IN (%s, %s)
                 AND source_provider_id = (
                   SELECT id FROM source_providers WHERE code='vgcollect'
                 )""",
            ("https://www.vgcollect.com/item/79299", "https://www.vgcollect.com/item/79300"),
        ).fetchall()
    assert saved_links == [("https://www.vgcollect.com/item/79300",)]

    # Removing the association keeps the physical collection entry and its personal data.
    unlinked = client.post(
        f"/collection/{entry_id}/unlink-vgcollect",
        follow_redirects=False,
    )
    assert unlinked.status_code == 303
    unlinked_detail = client.get(unlinked.headers["location"])
    assert "Link to VGCollect" in unlinked_detail.text
    assert "Refresh VGCollect data" not in unlinked_detail.text
    assert "Mint" in unlinked_detail.text
    assert "€12.50" in unlinked_detail.text
    assert "My personal copy" in unlinked_detail.text


def test_taxonomy_manager_explains_display_order_for_all_sections(client) -> None:
    page = client.get("/taxonomy")
    assert page.status_code == 200
    help_text = (
        "Display order controls where entries appear in lists and selection menus. "
        "Lower numbers appear first."
    )
    assert page.text.count(help_text) == 4
    assert page.text.count('name="sort_order"') >= 8


def test_manual_artwork_upload_replace_and_remove(client, monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("app.web.settings.artwork_dir", str(tmp_path))
    software = next(
        item_type
        for item_type in client.get("/api/taxonomy/types").json()
        if item_type["code"] == "SOFTWARE" and item_type["parent_id"] is None
    )
    created = client.post(
        "/api/collection",
        json={"display_name": "Manual artwork test", "item_type_id": software["id"]},
    )
    assert created.status_code == 201
    entry_id = created.json()["id"]

    # Minimal PNG signature is sufficient for the server's format sniffing test.
    png = bytes.fromhex("89504e470d0a1a0a") + b"test-image-data"
    uploaded = client.post(
        f"/collection/{entry_id}/artwork/upload",
        files={"artwork": ("cover.png", png, "image/png")},
        follow_redirects=False,
    )
    assert uploaded.status_code == 303
    detail = client.get(f"/collection/{entry_id}")
    assert "Manual artwork" in detail.text
    item_details, edit_details = detail.text.split("<h2>Edit item details</h2>", 1)
    assert "Upload your own cover image" not in item_details
    assert "Replace current artwork" in edit_details
    artwork_url = next(
        line.split('src="', 1)[1].split('"', 1)[0]
        for line in detail.text.splitlines()
        if "artwork/" in line and "src=" in line
    )
    filename = artwork_url.rsplit("/", 1)[-1]
    assert (tmp_path / filename).read_bytes() == png
    served = client.get(f"/artwork/{filename}")
    assert served.status_code == 200
    assert served.content == png

    replacement = bytes.fromhex("ffd8ff") + b"replacement-jpeg-data"
    replaced = client.post(
        f"/collection/{entry_id}/artwork/upload",
        files={"artwork": ("new-cover.jpg", replacement, "image/jpeg")},
        follow_redirects=False,
    )
    assert replaced.status_code == 303
    assert not (tmp_path / filename).exists()
    detail = client.get(f"/collection/{entry_id}")
    assert "Manual artwork" in detail.text

    detail_before_remove = client.get(f"/collection/{entry_id}")
    replacement_url = next(
        line.split('src="', 1)[1].split('"', 1)[0]
        for line in detail_before_remove.text.splitlines()
        if "artwork/" in line and "src=" in line
    )
    replacement_filename = replacement_url.rsplit("/", 1)[-1]
    assert (tmp_path / replacement_filename).exists()

    removed = client.post(
        f"/collection/{entry_id}/artwork/remove",
        follow_redirects=False,
    )
    assert removed.status_code == 303
    assert not (tmp_path / replacement_filename).exists()
    detail = client.get(f"/collection/{entry_id}")
    assert "Manual artwork</p>" not in detail.text
    item_details, edit_details = detail.text.split("<h2>Edit item details</h2>", 1)
    assert "Upload your own cover image" in item_details
    assert "Upload artwork" in edit_details


def test_manual_artwork_upload_rejects_non_image_files(client, monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("app.web.settings.artwork_dir", str(tmp_path))
    software = next(
        item_type
        for item_type in client.get("/api/taxonomy/types").json()
        if item_type["code"] == "SOFTWARE" and item_type["parent_id"] is None
    )
    created = client.post(
        "/api/collection",
        json={"display_name": "Invalid artwork test", "item_type_id": software["id"]},
    )
    response = client.post(
        f"/collection/{created.json()['id']}/artwork/upload",
        files={"artwork": ("not-image.txt", b"not an image", "text/plain")},
    )
    assert response.status_code == 400
    assert "Unsupported image" in response.text
    assert list(tmp_path.iterdir()) == []



def test_vgcollect_refresh_review_marks_matching_values_and_omits_manual_comparison_inputs(
    client, monkeypatch
) -> None:
    import os
    import uuid

    import psycopg

    dsn = os.environ["SAVGTRACKER_DATABASE_URL"].replace(
        "postgresql+asyncpg://", "postgresql://", 1
    )
    with psycopg.connect(dsn) as connection:
        connection.execute(
            "UPDATE source_providers SET is_enabled = TRUE WHERE code = 'vgcollect'"
        )

    async def fake_fetch(_url: str) -> dict[str, str | None]:
        return {
            "source_url": "https://www.vgcollect.com/item/79301",
            "source_record_key": "79301",
            "display_name": "Matching title",
            "description": "Fetched description",
            "image_url": None,
            "product_code": "MATCH-001",
            "barcode": None,
            "release_year": "1994",
            "publisher": "Virgin",
            "genre": None,
            "system_name": None,
            "region_code": None,
        }

    monkeypatch.setattr("app.web.fetch_vgcollect_item", fake_fetch)
    software = next(
        item_type for item_type in client.get("/api/taxonomy/types").json()
        if item_type["code"] == "SOFTWARE" and item_type["parent_id"] is None
    )
    created = client.post(
        "/collection",
        data={
            "display_name": "Matching title",
            "item_type_id": software["id"],
            "release_year": "1994",
            "product_code": "MATCH-001",
        },
        follow_redirects=False,
    )
    entry_id = created.headers["location"].rsplit("/", 1)[-1]
    with psycopg.connect(dsn) as connection:
        provider_id = connection.execute(
            "SELECT id FROM source_providers WHERE code = 'vgcollect'"
        ).fetchone()[0]
        connection.execute(
            """INSERT INTO entry_source_records
               (collection_entry_id, source_provider_id, source_url, source_record_key)
               VALUES (%s, %s, %s, %s)""",
            (uuid.UUID(entry_id), provider_id, "https://www.vgcollect.com/item/79301", "79301"),
        )

    response = client.post(f"/collection/{entry_id}/refresh-vgcollect/preview")
    assert response.status_code == 200
    assert response.text.count("MATCH</span>") >= 3
    assert "Fetched description" in response.text
    assert "Virgin" in response.text
    assert "Current:" not in response.text
    assert "Fetched:" not in response.text
    assert '<input name="display_name"' not in response.text
    assert '<textarea name="description"' not in response.text
    assert 'name="apply_description"' in response.text


def test_collection_scan_button_navigates_to_auto_launching_scanner_page(client) -> None:
    page = client.get("/collection")
    assert page.status_code == 200
    assert 'href="collection/barcode-scan" data-barcode-launch' in page.text

    scanner = client.get("/collection/barcode-scan")
    assert scanner.status_code == 200
    assert "Home Assistant scanner opens automatically" in scanner.text
    script = client.get("/static/app.js").text
    assert 'has("barcode")) startNativeScan();' in script
    assert "document.querySelector(\"[data-barcode-launch]\")" not in script

def test_barcode_scanner_searches_all_matches_and_prefills_new_item(client) -> None:
    software = next(
        item_type
        for item_type in client.get("/api/taxonomy/types").json()
        if item_type["code"] == "SOFTWARE" and item_type["parent_id"] is None
    )
    for title, barcode in (
        ("Barcode Search Copy A", "012-345-678-905"),
        ("Barcode Search Copy B", "012345678905"),
    ):
        created = client.post(
            "/collection",
            data={
                "display_name": title,
                "item_type_id": software["id"],
                "barcode": barcode,
                "purchase_currency": "EUR",
            },
            follow_redirects=False,
        )
        assert created.status_code == 303

    page = client.get("/collection/barcode-scan")
    assert page.status_code == 200
    assert "Scan a barcode" in page.text
    assert '<div class="barcode-camera" hidden>' in page.text
    assert "Enter barcode manually" in page.text
    scanner_script = client.get("/static/app.js").text
    assert "bar_code/scan" in scanner_script
    assert "bar_code/scan_result" in scanner_script
    assert "ha_barcode_bridge.js" in scanner_script
    assert 'has("barcode")) startNativeScan();' in scanner_script
    assert "BarcodeDetector" in scanner_script
    assert 'const entryPath = auditMode ? "audits/" : "collection/";' in scanner_script
    assert 'const profileUrl = (entryId) => {' in scanner_script
    assert 'if (auditMode) url.searchParams.set("source", "barcode");' in scanner_script
    assert 'window.location.assign(profileUrl(payload.matches[0].id));' in scanner_script
    assert 'link.href = profileUrl(entry.id);' in scanner_script
    native_bridge = client.get("/static/ha_barcode_bridge.js")
    assert native_bridge.status_code == 200
    assert "savgtracker-native-barcode-request" in native_bridge.text
    assert "const frame = event.source;" in native_bridge.text
    assert "window.externalAppV2.postMessage" in native_bridge.text
    assert "window.__savgTrackerStartBarcodeScan" not in native_bridge.text
    assert "bar_code/scan" in native_bridge.text
    assert "bar_code/scan_result" in native_bridge.text
    assert "messageType === \"bar_code/scan_result\"" in native_bridge.text
    assert "message?.command === \"bar_code/scan_result\"" in native_bridge.text
    assert "const resultType = message.command || messageType;" in native_bridge.text
    assert "closeNativeScanner" in native_bridge.text
    assert "id: allocateMessageId()" in native_bridge.text
    assert "Date.now()" not in native_bridge.text

    results = client.get("/collection/barcode-search", params={"barcode": "012345678905"})
    assert results.status_code == 200
    payload = results.json()
    assert payload["barcode"] == "012345678905"
    assert {entry["display_name"] for entry in payload["matches"]} == {
        "Barcode Search Copy A",
        "Barcode Search Copy B",
    }

    upc_a_entry = client.post(
        "/collection",
        data={
            "display_name": "UPC-A Expanded Copy",
            "item_type_id": software["id"],
            "barcode": "042100005264",
            "purchase_currency": "EUR",
        },
        follow_redirects=False,
    )
    assert upc_a_entry.status_code == 303
    upc_e_results = client.get("/collection/barcode-search", params={"barcode": "04252614"})
    assert upc_e_results.status_code == 200
    assert "UPC-A Expanded Copy" in {
        entry["display_name"] for entry in upc_e_results.json()["matches"]
    }

    no_match = client.get("/collection/barcode-search", params={"barcode": "999999999999"})
    assert no_match.status_code == 200
    assert no_match.json()["matches"] == []
    add_page = client.get("/collection/new", params={"barcode": "999999999999"})
    assert add_page.status_code == 200
    assert 'name="barcode" value="999999999999"' in add_page.text


def test_taxonomy_manager_explains_each_category(client) -> None:
    page = client.get("/taxonomy")
    assert page.status_code == 200
    for description in (
        "Regions identify the release market",
        "Systems represent consoles and platforms",
        "Media formats describe the physical carrier",
        "Item types classify what the physical item is",
    ):
        assert description in page.text



def test_stats_dashboard_aggregates_games_and_excludes_hardware(client) -> None:
    from datetime import date, timedelta
    from decimal import Decimal

    from app.web import local_today

    taxonomy = client.get("/api/taxonomy/types").json()
    software = next(
        item for item in taxonomy
        if item["code"] == "SOFTWARE" and item["parent_id"] is None
    )
    hardware = next(
        item for item in taxonomy
        if item["code"] == "HARDWARE" and item["parent_id"] is None
    )
    today = local_today()
    previous_month = today.replace(day=1) - timedelta(days=1)

    region_created = client.post(
        "/taxonomy/regions",
        data={"code": "CI-STATS", "name": "CI Stats Region"},
        follow_redirects=False,
    )
    assert region_created.status_code == 303
    region = next(
        item for item in client.get("/api/taxonomy/regions", params={"active_only": "false"}).json()
        if item["code"] == "CI-STATS"
    )
    system_created = client.post(
        "/taxonomy/systems",
        data={
            "code": "CI-STATS-SYSTEM",
            "name": "CI Stats System",
            "region_id": region["id"],
        },
        follow_redirects=False,
    )
    assert system_created.status_code == 303
    system = next(
        item for item in client.get("/api/taxonomy/systems", params={"active_only": "false"}).json()
        if item["code"] == "CI-STATS-SYSTEM"
    )

    current_game = client.post(
        "/api/collection",
        json={
            "display_name": "Current Month Stats Game",
            "item_type_id": software["id"],
            "system_id": system["id"],
            "region_id": region["id"],
            "purchase_date": today.isoformat(),
            "purchase_price": "12.50",
            "pricecharting_status": "yes",
            "last_audited_at": today.isoformat(),
        },
    )
    assert current_game.status_code == 201
    current_id = current_game.json()["id"]
    complete = client.patch(
        f"/api/collection/{current_id}/contents",
        json=[
            {"component_key": "box", "status": "yes"},
            {"component_key": "manual", "status": "yes"},
            {"component_key": "media", "status": "yes"},
        ],
    )
    assert complete.status_code == 200

    previous_game = client.post(
        "/api/collection",
        json={
            "display_name": "Previous Month Stats Game",
            "item_type_id": software["id"],
            "system_id": system["id"],
            "purchase_date": previous_month.isoformat(),
            "purchase_price": "7.50",
            "pricecharting_status": "no",
        },
    )
    assert previous_game.status_code == 201
    previous_id = previous_game.json()["id"]

    previous_year_game = client.post(
        "/api/collection",
        json={
            "display_name": "Previous Year Stats Game",
            "item_type_id": software["id"],
            "purchase_date": date(today.year - 1, 6, 1).isoformat(),
            "purchase_price": "20.00",
            "pricecharting_status": "na",
        },
    )
    assert previous_year_game.status_code == 201
    incomplete = client.patch(
        f"/api/collection/{previous_id}/contents",
        json=[
            {"component_key": "box", "status": "no"},
            {"component_key": "manual", "status": "no"},
            {"component_key": "media", "status": "yes"},
        ],
    )
    assert incomplete.status_code == 200

    hardware_recent = client.post(
        "/api/collection",
        json={
            "display_name": "Hardware Must Not Count As Game",
            "item_type_id": hardware["id"],
            "system_id": system["id"],
            "region_id": region["id"],
            "purchase_date": today.isoformat(),
            "purchase_price": "100.00",
            "last_audited_at": (today - timedelta(days=365 * 6)).isoformat(),
        },
    )
    assert hardware_recent.status_code == 201
    hardware_never = client.post(
        "/api/collection",
        json={
            "display_name": "Untracked Hardware",
            "item_type_id": hardware["id"],
            "purchase_date": today.isoformat(),
        },
    )
    assert hardware_never.status_code == 201

    stats = client.get("/stats")
    assert stats.status_code == 200
    assert current_game.json()["purchase_price"] == "12.50"
    assert previous_game.json()["purchase_price"] == "7.50"
    assert "Your collection, in numbers." in stats.text
    all_entries = client.get("/api/collection").json()
    types = client.get("/api/taxonomy/types").json()
    software_root = next(
        item for item in types
        if item["code"] == "SOFTWARE" and item["parent_id"] is None
    )
    software_ids = {software_root["id"]} | {
        item["id"] for item in types if item["parent_id"] == software_root["id"]
    }
    games = [item for item in all_entries if item["item_type_id"] in software_ids]
    current_year_prices = [
        Decimal(str(item["purchase_price"]))
        for item in games
        if item["purchase_price"] is not None
        and item["purchase_date"] is not None
        and date(today.year, 1, 1)
        <= date.fromisoformat(item["purchase_date"]) < today + timedelta(days=1)
    ]
    previous_year_prices = [
        Decimal(str(item["purchase_price"]))
        for item in games
        if item["purchase_price"] is not None
        and item["purchase_date"] is not None
        and date(today.year - 1, 1, 1)
        <= date.fromisoformat(item["purchase_date"]) < date(today.year, 1, 1)
    ]
    expected_current_average = (
        sum(current_year_prices, Decimal("0.00")) / len(current_year_prices)
    )
    expected_previous_average = (
        sum(previous_year_prices, Decimal("0.00")) / len(previous_year_prices)
    )
    expected_change_pct = (
        (expected_current_average - expected_previous_average)
        / expected_previous_average * Decimal("100")
    )
    assert 'href="collection?stat=all_games"' in stats.text
    assert f">{len(games)} GAMES ↗</a>" in stats.text
    assert "AVERAGE SPENT PER GAME · CURRENT YEAR" in stats.text
    assert "AVERAGE SPENT PER GAME · PREVIOUS YEAR" in stats.text
    assert f"€{expected_current_average:.2f}" in stats.text
    assert f"€{expected_previous_average:.2f}" in stats.text
    if expected_change_pct > 0:
        assert f"↑ {expected_change_pct:.1f}% increase" in stats.text
    elif expected_change_pct < 0:
        assert f"↓ {-expected_change_pct:.1f}% decrease" in stats.text
    else:
        assert "0.0% · no change" in stats.text

    current_average_entries = client.get(
        "/collection", params={"stat": "average_year", "period": "current_year"}
    )
    previous_average_entries = client.get(
        "/collection", params={"stat": "average_year", "period": "previous_year"}
    )
    assert "Current Month Stats Game" in current_average_entries.text
    assert "Previous Year Stats Game" in previous_average_entries.text
    assert "Hardware Must Not Count As Game" not in current_average_entries.text
    month_start = today.replace(day=1)
    previous_month_start = (month_start - timedelta(days=1)).replace(day=1)

    def spend_between(start, end):
        return sum(
            (
                Decimal(str(item["purchase_price"]))
                for item in games
                if item["purchase_price"] is not None
                and item["purchase_date"] is not None
                and start <= date.fromisoformat(item["purchase_date"]) < end
            ),
            Decimal("0.00"),
        )

    assert f"€{spend_between(month_start, today + timedelta(days=1)):.2f}" in stats.text
    assert f"€{spend_between(previous_month_start, month_start):.2f}" in stats.text

    assert "CI Stats System" in stats.text
    assert "CI Stats Region" in stats.text
    assert "Games" in stats.text
    assert "Complete" in stats.text
    assert "Missing manual" in stats.text
    assert "Missing media" in stats.text
    assert "Missing box" in stats.text
    assert "NEVER AUDITED" in stats.text
    assert "AUDITED WITHIN 5 YEARS" in stats.text
    assert "OVERDUE · OVER 5 YEARS" in stats.text
    assert "TRACKED · YES" in stats.text
    assert "NOT TRACKED · NO" in stats.text
    assert "NOT APPLICABLE · N/A" in stats.text
    assert "Hardware Must Not Count As Game" not in stats.text
    assert "€100.00" not in stats.text
    assert "name=\"purchase_currency\"" not in client.get("/collection/new").text
    assert "name=\"purchase_currency\"" not in client.get(f"/collection/{current_id}").text


def test_audit_quick_profile_shows_existing_condition_contents_and_comments(client) -> None:
    software = next(
        item for item in client.get("/api/taxonomy/types").json()
        if item["code"] == "SOFTWARE" and item["parent_id"] is None
    )
    created = client.post(
        "/api/collection",
        json={
            "display_name": "Audit Profile With Notes",
            "item_type_id": software["id"],
            "condition": "Very good",
            "condition_notes": "Small crease on the outer sleeve",
            "vendor_comments": "Bought at a local retro fair",
            "comments": "Keep with the Japanese edition",
        },
    )
    assert created.status_code == 201
    entry_id = created.json()["id"]
    updated = client.patch(
        f"/api/collection/{entry_id}/contents",
        json=[
            {"component_key": "box", "status": "yes", "description": None},
            {"component_key": "manual", "status": "no", "description": None},
        ],
    )
    assert updated.status_code == 200

    profile = client.get(f"/audits/{entry_id}")
    assert profile.status_code == 200
    assert "Condition and physical contents" in profile.text
    assert "Very good" in profile.text
    assert "Box" in profile.text
    assert "Manual" in profile.text
    assert "Small crease on the outer sleeve" in profile.text
    assert "Bought at a local retro fair" in profile.text
    assert "Keep with the Japanese edition" in profile.text
    assert "Record audit today" in profile.text




def test_stats_dashboard_has_obi_only_completeness_by_system_and_filtered_drilldowns(
    client,
) -> None:
    software = next(
        item for item in client.get("/api/taxonomy/types").json()
        if item["code"] == "SOFTWARE" and item["parent_id"] is None
    )
    created = client.post(
        "/taxonomy/systems",
        data={"code": "OBI-STATS", "name": "OBI Stats System"},
        follow_redirects=False,
    )
    assert created.status_code == 303
    system = next(
        item for item in client.get("/api/taxonomy/systems", params={"active_only": "false"}).json()
        if item["code"] == "OBI-STATS"
    )
    for name, obi_status, other_status in (
        ("OBI Present Game", "yes", "no"),
        ("OBI Missing Game", "no", "yes"),
        ("OBI Unassessed Game", "na", "yes"),
    ):
        created_entry = client.post(
            "/api/collection",
            json={
                "display_name": name,
                "item_type_id": software["id"],
                "system_id": system["id"],
            },
        )
        assert created_entry.status_code == 201
        entry_id = created_entry.json()["id"]
        updated = client.patch(
            f"/api/collection/{entry_id}/contents",
            json=[
                {"component_key": "obi", "status": obi_status},
                {"component_key": "box", "status": other_status},
                {"component_key": "manual", "status": other_status},
                {"component_key": "media", "status": other_status},
            ],
        )
        assert updated.status_code == 200

    stats = client.get("/stats")
    assert stats.status_code == 200
    assert "Game completeness by system - OBI" in stats.text
    assert "OBI Stats System" in stats.text
    assert "OBI present" in stats.text
    assert "Missing OBI" in stats.text
    obi_section = stats.text.split("Game completeness by system - OBI", 1)[1].split(
        "Audit status", 1
    )[0]
    assert "Not assessed" not in obi_section
    assert "completeness=obi_yes&amp;system=" in stats.text
    assert "completeness=obi_no&amp;system=" in stats.text
    assert "completeness=obi_not_assessed&amp;system=" not in stats.text

    expected = {
        "obi_yes": "OBI Present Game",
        "obi_no": "OBI Missing Game",
    }
    for status, expected_name in expected.items():
        result = client.get(
            "/collection",
            params={"stat": "completeness", "completeness": status, "system": system["id"]},
        )
        assert result.status_code == 200
        assert expected_name in result.text
        other_names = (
            {"OBI Present Game", "OBI Missing Game", "OBI Unassessed Game"}
            - {expected_name}
        )
        for other_name in other_names:
            assert other_name not in result.text


def test_vgcollect_import_succeeds_when_cover_download_times_out(
    client, monkeypatch
) -> None:
    import os

    import httpx
    import psycopg

    dsn = os.environ["SAVGTRACKER_DATABASE_URL"].replace(
        "postgresql+asyncpg://", "postgresql://", 1
    )
    with psycopg.connect(dsn) as connection:
        connection.execute(
            "UPDATE source_providers SET is_enabled = TRUE WHERE code = 'vgcollect'"
        )

    async def fake_cache(_url: str) -> str:
        raise httpx.ConnectTimeout("cover host did not respond")

    monkeypatch.setattr("app.web.cache_cover_image", fake_cache)
    software = next(
        item_type
        for item_type in client.get("/api/taxonomy/types").json()
        if item_type["code"] == "SOFTWARE" and item_type["parent_id"] is None
    )
    confirmed = client.post(
        "/collection/import/confirm",
        data={
            "source_url": "https://www.vgcollect.com/item/79298",
            "display_name": "Artwork timeout regression test",
            "item_type_id": software["id"],
            "image_url": "https://cdn.example/cover.jpg",
        },
        follow_redirects=False,
    )
    assert confirmed.status_code == 303
    detail = client.get(confirmed.headers["location"])
    assert detail.status_code == 200
    assert "Artwork timeout regression test" in detail.text
    assert "VGCollect — original item page" in detail.text
    assert '<img src="artwork/' not in detail.text



def test_detail_editor_links_bundle_to_main_item(client) -> None:
    types_response = client.get("/api/taxonomy/types")
    software = next(
        item_type
        for item_type in types_response.json()
        if item_type["code"] == "SOFTWARE" and item_type["parent_id"] is None
    )

    main_response = client.post(
        "/api/collection",
        json={"display_name": "Bundle Main Release", "item_type_id": software["id"]},
    )
    bundle_response = client.post(
        "/api/collection",
        json={"display_name": "Compilation Bundle", "item_type_id": software["id"]},
    )
    main_entry = main_response.json()
    bundle_entry = bundle_response.json()

    bundle_page = client.get(f"/collection/{bundle_entry['id']}")
    assert bundle_page.status_code == 200
    assert '<option value="bundle"' in bundle_page.text

    linked = client.post(
        f"/collection/{bundle_entry['id']}/details",
        data={
            "display_name": "Compilation Bundle",
            "item_type_id": software["id"],
            "related_entry_id": main_entry["id"],
            "relationship_kind": "bundle",
        },
        follow_redirects=False,
    )
    assert linked.status_code == 303

    bundle_page = client.get(f"/collection/{bundle_entry['id']}")
    assert "Bundle of" in bundle_page.text
    assert "Bundle Main Release" in bundle_page.text
    main_page = client.get(f"/collection/{main_entry['id']}")
    assert "Compilation Bundle (bundle)" in main_page.text
