import pytest

from app.services.url_import import ImportPageError, normalize_vgcollect_url, parse_item_page


def test_normalize_vgcollect_item_url() -> None:
    url, key = normalize_vgcollect_url("https://vgcollect.com/item/79297?ref=share#details")
    assert url == "https://www.vgcollect.com/item/79297"
    assert key == "79297"


@pytest.mark.parametrize(
    "url",
    [
        "http://www.vgcollect.com/item/79297",
        "https://vgcollect.com.evil.example/item/79297",
        "https://example.com/item/79297",
        "https://user:pass@vgcollect.com/item/79297",
        "https://vgcollect.com:8443/item/79297",
        "https://vgcollect.com/",
        "https://vgcollect.com/item/abc",
    ],
)
def test_reject_unsafe_or_non_item_urls(url: str) -> None:
    with pytest.raises(ImportPageError):
        normalize_vgcollect_url(url)


def test_parse_open_graph_and_jsonld_metadata() -> None:
    html = """
    <html><head>
      <title>Syndicate - Sega Mega CD [EU] | VGCollect</title>
      <meta property="og:title" content="Syndicate - Sega Mega CD [EU] | VGCollect">
      <meta property="og:description" content="European release">
      <meta property="og:image" content="https://cdn.example/cover.jpg">
      <script type="application/ld+json">
      {"@context":"https://schema.org","@type":"Product","name":"Syndicate",
       "sku":"T-88065-50","gtin13":"3455192256440","datePublished":"1994-01-01",
       "brand":{"@type":"Brand","name":"Virgin"}}
      </script>
    </head></html>
    """
    parsed = parse_item_page(html, "https://www.vgcollect.com/item/79297", "79297")
    assert parsed["display_name"] == "Syndicate - Sega Mega CD [EU]"
    assert parsed["description"] == "European release"
    assert parsed["product_code"] == "T-88065-50"
    assert parsed["barcode"] == "3455192256440"
    assert parsed["release_year"] == "1994"
    assert parsed["publisher"] == "Virgin"
    assert parsed["system_name"] == "Sega Mega CD"
    assert parsed["region_code"] == "PAL"
    assert parsed["image_url"] == "https://cdn.example/cover.jpg"


def test_parse_vgcollect_release_date_from_visible_field_and_meta() -> None:
    html = """
    <html><head>
      <meta property="og:title" content="Panzer Dragoon Saga">
      <meta itemprop="releaseDate" content="1998-01-29">
    </head><body>
      <table><tr><th>Release Date</th><td>January 29, 1998</td></tr></table>
    </body></html>
    """
    parsed = parse_item_page(html, "https://www.vgcollect.com/item/123", "123")
    assert parsed["release_year"] == "1998"


def test_parse_vgcollect_release_date_from_table_without_jsonld() -> None:
    html = """
    <html><head><title>Test Game</title></head>
    <body><table><tr><td>Release Date:</td><td>1996</td></tr></table></body></html>
    """
    parsed = parse_item_page(html, "https://www.vgcollect.com/item/124", "124")
    assert parsed["release_year"] == "1996"


def test_parse_vgcollect_item_number_and_barcode_labels() -> None:
    html = """
    <html><head><title>Test Game | VGCollect</title></head>
    <body><table>
      <tr><th>Item Number:</th><td>SLUS-01234</td></tr>
      <tr><th>Barcode:</th><td>0711719700123</td></tr>
    </table></body></html>
    """
    parsed = parse_item_page(html, "https://www.vgcollect.com/item/125", "125")
    assert parsed["product_code"] == "SLUS-01234"
    assert parsed["barcode"] == "0711719700123"


def test_delete_icon_is_inside_item_details_panel() -> None:
    from pathlib import Path

    template = (
        Path(__file__).parents[1]
        / "app"
        / "templates"
        / "collection_detail.html"
    ).read_text()
    item_details_start = template.index("<h2>Item details</h2>")
    physical_contents_start = template.index("<h2>Condition and physical contents</h2>")
    delete_action = template.index('class="item-delete-action"')
    assert item_details_start < delete_action < physical_contents_start
    assert 'action="collection/{{ entry.id }}/delete"' in template
    assert 'aria-label="Delete entry"' in template
    assert "<h2>Delete entry</h2>" not in template


def test_vgcollect_fetch_timeout_is_extended() -> None:
    from pathlib import Path

    source = (
        Path(__file__).parents[1]
        / "app"
        / "services"
        / "url_import.py"
    ).read_text()
    assert "timeout=httpx.Timeout(90.0, connect=15.0)" in source


def test_vgcollect_import_form_shows_loading_feedback() -> None:
    from pathlib import Path

    template = (
        Path(__file__).parents[1]
        / "app"
        / "templates"
        / "collection_import.html"
    ).read_text()
    assert 'id="vgcollect-fetch-status"' in template
    assert 'role="status"' in template
    assert "Fetching information from VGCollect" in template
    assert "up to 90 seconds" in template
    assert 'class="loading-spinner"' in template


def test_parse_vgcollect_publisher_from_visible_label_without_jsonld() -> None:
    html = """
    <html><head><title>Test Game | VGCollect</title></head>
    <body><table>
      <tr><th>Publisher:</th><td>Acclaim Entertainment</td></tr>
    </table></body></html>
    """
    parsed = parse_item_page(html, "https://www.vgcollect.com/item/126", "126")
    assert parsed["publisher"] == "Acclaim Entertainment"


def test_parse_vgcollect_publisher_prefers_visible_label_to_jsonld_brand() -> None:
    html = """
    <html><head><title>Test Game | VGCollect</title>
      <script type="application/ld+json">
      {"@type":"Product","name":"Test Game","brand":{"@type":"Brand","name":"Generic Brand"}}
      </script>
    </head><body><table>
      <tr><th>Publisher:</th><td>Actual Publisher</td></tr>
    </table></body></html>
    """
    parsed = parse_item_page(html, "https://www.vgcollect.com/item/127", "127")
    assert parsed["publisher"] == "Actual Publisher"



def test_parse_vgcollect_publisher_s_label_without_jsonld() -> None:
    # This is the exact label used in VGCollect's live item-page details.
    html = """
    <html><head><title>Road Avenger | VGCollect</title></head>
    <body><table>
      <tr><th>Publisher(s):</th><td>Sega</td></tr>
    </table></body></html>
    """
    parsed = parse_item_page(html, "https://www.vgcollect.com/item/44000", "44000")
    assert parsed["publisher"] == "Sega"


def test_parse_vgcollect_publisher_s_label_precedes_jsonld_brand() -> None:
    html = """
    <html><head><title>Road Avenger | VGCollect</title>
      <script type="application/ld+json">
      {"@type":"Product","name":"Road Avenger","brand":{"@type":"Brand","name":"Generic Brand"}}
      </script>
    </head><body><table>
      <tr><th>Publisher(s):</th><td>Sega</td></tr>
    </table></body></html>
    """
    parsed = parse_item_page(html, "https://www.vgcollect.com/item/44000", "44000")
    assert parsed["publisher"] == "Sega"
