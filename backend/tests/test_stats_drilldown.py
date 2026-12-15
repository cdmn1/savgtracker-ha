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

    stats = client.get("/stats")
    assert stats.status_code == 200
    assert "collection?stat=average_year&amp;period=current_year" in stats.text
    assert "collection?stat=average_year&amp;period=previous_year" in stats.text
    assert "collection?stat=all_games" in stats.text
    assert "collection?stat=period" in stats.text
    assert "collection?stat=pricecharting&amp;tracking=yes" in stats.text
    assert "collection?stat=audit&amp;audit_status=never" in stats.text

    all_games = client.get("/collection", params={"stat": "all_games"})
    assert all_games.status_code == 200
    assert "Stats Drilldown Fixture" in all_games.text

    average = client.get(
        "/collection", params={"stat": "average_year", "period": "current_year"}
    )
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
