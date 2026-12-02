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
