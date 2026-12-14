from datetime import date

def test_stats_figures_open_matching_filtered_collection_entries(client) -> None:
    software = next(
        item_type
        for item_type in client.get("/api/taxonomy/types").json()
        if item_type["code"].casefold() == "software" and item_type["parent_id"] is None
    )
    created = client.post(
        "/api/collection",
        json={
            "display_name": "Stats Drilldown Fixture",
            "item_type_id": software["id"],
            "purchase_date": date.today().isoformat(),
            "purchase_price": "12.50",
            "pricecharting_status": "yes",
        },
    )
    assert created.status_code == 201
    entry_id = created.json()["id"]

    stats = client.get("/stats")
    assert stats.status_code == 200
    assert "collection?stat=average_spend" in stats.text
    assert "collection?stat=period" in stats.text
    assert f"collection?stat=pricecharting&amp;tracking=yes" in stats.text
    assert f"collection?stat=audit&amp;audit_status=never" in stats.text

    average = client.get("/collection", params={"stat": "average_spend"})
    assert average.status_code == 200
    assert "Stats Drilldown Fixture" in average.text
    assert "Filtered from Stats" in average.text

    period = client.get(
        "/collection",
        params={"stat": "period", "period": "current_year"},
    )
    assert period.status_code == 200
    assert "Stats Drilldown Fixture" in period.text

    tracked = client.get(
        "/collection",
        params={"stat": "pricecharting", "tracking": "yes"},
    )
    assert tracked.status_code == 200
    assert "Stats Drilldown Fixture" in tracked.text

    never_audited = client.get(
        "/collection",
        params={"stat": "audit", "audit_status": "never"},
    )
    assert never_audited.status_code == 200
    assert "Stats Drilldown Fixture" in never_audited.text

    not_tracked = client.get(
        "/collection",
        params={"stat": "pricecharting", "tracking": "no"},
    )
    assert not_tracked.status_code == 200
    assert "Stats Drilldown Fixture" not in not_tracked.text

    filtered_search = client.get(
        "/collection",
        params={"stat": "pricecharting", "tracking": "yes", "q": "Drilldown"},
    )
    assert filtered_search.status_code == 200
    assert "Stats Drilldown Fixture" in filtered_search.text
    assert 'name="tracking" value="yes"' in filtered_search.text
