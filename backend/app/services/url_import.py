import asyncio
import ipaddress
import json
import re
import socket
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx

ALLOWED_HOSTS = {"vgcollect.com", "www.vgcollect.com"}
MAX_PAGE_BYTES = 2 * 1024 * 1024
ITEM_PATH = re.compile(r"^/item/(\d+)/?$")


class ImportPageError(ValueError):
    """A submitted source page could not be safely imported."""


def normalize_vgcollect_url(raw_url: str) -> tuple[str, str]:
    try:
        parsed = urlsplit(raw_url.strip())
        port = parsed.port
    except ValueError as exc:
        raise ImportPageError("Enter a valid VGCollect item URL.") from exc

    host = (parsed.hostname or "").lower()
    match = ITEM_PATH.fullmatch(parsed.path)
    if (
        parsed.scheme.lower() != "https"
        or host not in ALLOWED_HOSTS
        or parsed.username
        or parsed.password
        or port not in (None, 443)
        or not match
    ):
        raise ImportPageError(
            "Only direct HTTPS links to a VGCollect item page are supported "
            "(vgcollect.com/item/...)."
        )

    record_key = match.group(1)
    canonical_host = "www.vgcollect.com"
    canonical_url = urlunsplit(("https", canonical_host, f"/item/{record_key}", "", ""))
    return canonical_url, record_key


async def _assert_public_dns(host: str) -> None:
    try:
        records = await asyncio.to_thread(
            socket.getaddrinfo, host, 443, type=socket.SOCK_STREAM
        )
    except OSError as exc:
        raise ImportPageError("VGCollect could not be resolved from this network.") from exc

    addresses = {record[4][0] for record in records}
    if not addresses or any(not ipaddress.ip_address(value).is_global for value in addresses):
        raise ImportPageError("The source hostname did not resolve to a public address.")


class _MetadataParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.title_parts: list[str] = []
        self.in_title = False
        self.in_jsonld = False
        self.jsonld_parts: list[str] = []
        self.table_cells: list[str] = []
        self.current_row: list[str] = []
        self.in_cell = False
        self.cell_parts: list[str] = []
        self.label_values: dict[str, str] = {}
        self.definition_label: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): value for key, value in attrs if value is not None}
        if tag.lower() == "meta":
            key = values.get("property") or values.get("name") or values.get("itemprop")
            content = values.get("content")
            if key and content:
                self.meta[key.lower()] = content.strip()
        elif tag.lower() == "title":
            self.in_title = True
        elif tag.lower() == "tr":
            self.current_row = []
        elif tag.lower() in {"td", "th"}:
            self.in_cell = True
            self.cell_parts = []
        elif tag.lower() == "dt":
            self.definition_label = ""
            self.in_cell = True
            self.cell_parts = []
        elif tag.lower() == "dd" and self.definition_label:
            self.in_cell = True
            self.cell_parts = []
        elif tag.lower() == "script" and values.get("type", "").lower() == "application/ld+json":
            self.in_jsonld = True

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "title":
            self.in_title = False
        elif tag in {"td", "th"}:
            value = " ".join(" ".join(self.cell_parts).split())
            self.current_row.append(value)
            self.in_cell = False
            if tag == "th" and value:
                self.definition_label = value.casefold()
        elif tag == "tr":
            if len(self.current_row) >= 2:
                self.label_values[self.current_row[0].rstrip(":").casefold()] = self.current_row[1]
            self.current_row = []
        elif tag == "dt":
            self.definition_label = (
                " ".join(" ".join(self.cell_parts).split()).rstrip(":").casefold()
            )
            self.in_cell = False
        elif tag == "dd":
            value = " ".join(" ".join(self.cell_parts).split())
            if self.definition_label and value:
                self.label_values[self.definition_label] = value
            self.in_cell = False
        elif tag == "script":
            self.in_jsonld = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        if self.in_jsonld:
            self.jsonld_parts.append(data)
        if self.in_cell:
            self.cell_parts.append(data)


def _jsonld_product(parts: list[str]) -> dict:
    def visit(value):
        if isinstance(value, list):
            for item in value:
                yield from visit(item)
        elif isinstance(value, dict):
            yield value
            graph = value.get("@graph")
            if graph:
                yield from visit(graph)
            for key, child in value.items():
                if key != "@graph" and isinstance(child, (dict, list)):
                    yield from visit(child)

    for raw in parts:
        try:
            document = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            continue
        for item in visit(document):
            item_type = item.get("@type", [])
            types = {item_type} if isinstance(item_type, str) else set(item_type)
            if types.intersection({"Product", "VideoGame", "Game"}):
                return item
    return {}


def parse_item_page(html: str, source_url: str, record_key: str) -> dict[str, str | None]:
    parser = _MetadataParser()
    parser.feed(html)
    product = _jsonld_product(parser.jsonld_parts)

    def first(*values):
        for value in values:
            if isinstance(value, list):
                value = value[0] if value else None
            if isinstance(value, dict):
                value = value.get("name") or value.get("url")
            if value is not None and str(value).strip():
                return str(value).strip()
        return None

    title = first(
        parser.meta.get("og:title"),
        parser.meta.get("twitter:title"),
        product.get("name"),
        " ".join(parser.title_parts),
    )
    if title:
        title = re.sub(r"\s*[|–-]\s*VGCollect\s*$", "", title, flags=re.IGNORECASE).strip()

    image = first(
        parser.meta.get("og:image"),
        parser.meta.get("twitter:image"),
        product.get("image"),
    )
    if image:
        image = urljoin(source_url, image)
        parsed_image = urlsplit(image)
        if parsed_image.scheme.lower() != "https" or not parsed_image.hostname:
            image = None
    description = first(
        parser.meta.get("og:description"),
        parser.meta.get("description"),
        product.get("description"),
    )
    release_date = first(
        parser.meta.get("product:release_date"),
        parser.meta.get("release_date"),
        parser.meta.get("releasedate"),
        parser.meta.get("datepublished"),
        product.get("datePublished"),
        product.get("releaseDate"),
        parser.label_values.get("release date"),
        parser.label_values.get("released"),
    )
    year_match = re.search(r"\b(19[5-9]\d|20\d\d|21\d\d)\b", release_date or "")
    # VGCollect exposes Publisher as a visible labelled field on item pages;
    # it is not consistently included in Schema.org JSON-LD.
    # VGCollect's item details label is "Publisher(s)" (plural), not
    # "Publisher". Accept both forms; keep structured metadata as fallback.
    publisher = first(
        parser.label_values.get("publisher(s)"),
        parser.label_values.get("publisher"),
        product.get("publisher"),
        product.get("brand"),
    )
    platform = first(product.get("gamePlatform"), product.get("operatingSystem"))
    region_code = None
    if title:
        suffix = re.search(r"\s+-\s+(.+?)\s+\[([^\]]+)\]\s*$", title)
        if suffix:
            platform = platform or suffix.group(1).strip()
            region_code = suffix.group(2).strip().upper()
    region_aliases = {
        "EU": "PAL", "EUR": "PAL", "PAL": "PAL",
        "JP": "NTSC-J", "JPN": "NTSC-J", "NTSC-J": "NTSC-J",
        "US": "NTSC-U", "USA": "NTSC-U", "NTSC-U": "NTSC-U",
    }
    region_code = region_aliases.get(region_code or "", region_code)
    return {
        "source_url": source_url,
        "source_record_key": record_key,
        "display_name": title,
        "description": description,
        "image_url": image,
        "product_code": first(
            parser.label_values.get("item number"),
            product.get("sku"), product.get("mpn"), product.get("productID"),
        ),
        "barcode": first(
            parser.label_values.get("barcode"),
            product.get("gtin13"), product.get("gtin12"),
            product.get("gtin14"), product.get("gtin8"),
        ),
        "release_year": year_match.group(1) if year_match else None,
        "publisher": publisher,
        "genre": first(product.get("genre"), parser.label_values.get("genre")),
        "system_name": platform,
        "region_code": region_code,
    }


async def fetch_vgcollect_item(raw_url: str) -> dict[str, str | None]:
    source_url, record_key = normalize_vgcollect_url(raw_url)
    await _assert_public_dns("www.vgcollect.com")

    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(90.0, connect=15.0),
            follow_redirects=False,
            trust_env=False,
            headers={"User-Agent": "SAVGTracker/0.1 (user-requested single-page import)"},
        ) as client:
            async with client.stream("GET", source_url) as response:
                if response.is_redirect:
                    raise ImportPageError(
                        "VGCollect redirected this link. Redirects are not followed for safety."
                    )
                if response.status_code == 403:
                    raise ImportPageError(
                        "VGCollect declined the request (HTTP 403). SAVG Tracker will not "
                        "bypass access controls; you can still add the item manually."
                    )
                if response.status_code != 200:
                    raise ImportPageError(
                        f"VGCollect returned HTTP {response.status_code}; try manual entry."
                    )
                content_type = response.headers.get("content-type", "").lower()
                if "text/html" not in content_type:
                    raise ImportPageError("The supplied VGCollect item URL did not return HTML.")
                length = response.headers.get("content-length")
                if length and length.isdigit() and int(length) > MAX_PAGE_BYTES:
                    raise ImportPageError("The source page is larger than the 2 MB import limit.")
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > MAX_PAGE_BYTES:
                        raise ImportPageError(
                            "The source page is larger than the 2 MB import limit."
                        )
    except httpx.TimeoutException as exc:
        raise ImportPageError(
            "VGCollect took too long to respond; try again or add manually."
        ) from exc
    except httpx.HTTPError as exc:
        raise ImportPageError(
            "Could not retrieve the VGCollect page; try manual entry."
        ) from exc

    html = bytes(body).decode("utf-8", errors="replace")
    preview = parse_item_page(html, source_url, record_key)
    if not preview["display_name"]:
        raise ImportPageError(
            "No title metadata was found on this page. You can still add the item manually."
        )
    return preview
