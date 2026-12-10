from __future__ import annotations

from datetime import date, datetime
from io import BytesIO
from typing import Any
from zipfile import BadZipFile, ZipFile
import xml.etree.ElementTree as ET

NS = {
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
    "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
}
OFFICE_VALUE = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
TABLE_VALUE = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"


COLUMNS = [
    "Code", "Name", "System", "Publisher", "Box", "Manual", "Manualpt", "Obi",
    "Sleeve", "RegCard", "Flyer", "Catalog", "FlyerDecription",
    "CatalogDescription", "Type", "Year", "Condition", "Media", "Comments",
    "Area", "Preço", "Vendor", "Dateof", "Avail", "Avail_check", "Subname",
    "Repetido/FS", "CódigoRepOr", "UltimaAudit", "PriceCharting", "Barcode",
    "ItemCode", "Maintenance",
]

SYSTEM_RENAMES = {
    "megadrive": "Mega Drive",
    "megacd": "Mega-CD",
    "neogeo mvs": "Neo Geo MVS",
    "sn es": "Super NES",
    "snes": "Super NES",
    "super nes": "Super NES",
    "playstation": "PlayStation",
    "playstation 2": "PlayStation 2",
    "playstation 3": "PlayStation 3",
    "playstation 4": "PlayStation 4",
    "playstation2-backup": "PlayStation 2 - BACKUP",
    "gamecube": "GameCube",
    "gameboy": "Game Boy",
    "gameboy advance": "Game Boy Advance",
    "gane gear": "Game Gear",
    "neogeo cd": "Neo Geo CD",
    "neogeo pocket": "Neo Geo Pocket",
    "wiiu": "Wii U",
    "dreamcast-backup": "Dreamcast - BACKUP",
}

REGION_DEFAULTS = {
    "E": ("PAL", "PAL"),
    "J": ("NTSC-J", "NTSC-J"),
    "U": ("NTSC-U", "NTSC-U"),
}
REGION_LABELS = {
    "E-PT": "Europe — Portugal",
    "E-FR": "Europe — France",
    "E-SCN": "Europe — Scandinavia",
    "PT": "Portugal",
    "HK": "Hong Kong",
    "K": "Korea",
    "BR": "Brazil",
}

MEDIA_RENAMES = {
    "gd-rom": "GD-ROM",
    "segamycard": "Sega My Card",
    "3.5in disk": "3.5-inch Disk",
    "magazine": "Magazine",
}

HARDWARE_TYPES = {
    "hw-console": "CONSOLE",
    "hw console": "CONSOLE",
    "hw-con": "CONSOLE",
    "hw-controller": "PERIPHERAL_CONTROLLER",
    "hw-memory card": "PERIPHERAL_MEMORY_CARD",
    "hw-cable": "PERIPHERAL_OTHER",
    "hw-other": "PERIPHERAL_OTHER",
    "hw-bundle": "ACCESSORY",
}


def _cell_value(cell: ET.Element) -> Any:
    value_type = cell.get(OFFICE_VALUE + "value-type")
    if value_type == "boolean":
        return cell.get(OFFICE_VALUE + "boolean-value") == "true"
    if value_type == "date":
        raw_date = cell.get(OFFICE_VALUE + "date-value")
        return raw_date[:10] if raw_date else None
    if value_type in {"float", "currency", "percentage"}:
        raw = cell.get(OFFICE_VALUE + "value")
        return raw if raw is not None else None
    paragraphs = [
        "".join(paragraph.itertext()).strip()
        for paragraph in cell.findall("text:p", NS)
    ]
    text_value = "\\n".join(item for item in paragraphs if item)
    if text_value:
        return text_value
    raw = cell.get(OFFICE_VALUE + "value")
    return raw if raw not in (None, "") else None


def read_main_sheet(payload: bytes) -> list[dict[str, Any]]:
    """Read the named Main sheet from an ODS file without loading blank columns."""
    try:
        with ZipFile(BytesIO(payload)) as archive:
            info = archive.getinfo("content.xml")
            if info.file_size > 100 * 1024 * 1024:
                raise ValueError("The spreadsheet content is unexpectedly large")
            content = archive.read("content.xml")
        root = ET.fromstring(content)
    except (BadZipFile, KeyError, ET.ParseError, OSError) as exc:
        raise ValueError("The uploaded file is not a readable OpenDocument spreadsheet") from exc
    sheet = root.find(".//table:table[@table:name='Main']", NS)
    if sheet is None:
        raise ValueError('The spreadsheet does not contain a sheet named "Main"')

    parsed: list[list[Any]] = []
    for row in sheet.findall("table:table-row", NS):
        values: list[Any] = []
        for cell in list(row):
            if cell.tag not in {
                "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}table-cell",
                "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}covered-table-cell",
            }:
                continue
            repeated = int(cell.get(TABLE_VALUE + "number-columns-repeated", "1"))
            cell_value = _cell_value(cell)
            for _ in range(min(repeated, len(COLUMNS) - len(values))):
                values.append(cell_value)
            if len(values) >= len(COLUMNS):
                break
        if any(value not in (None, "") for value in values):
            row_repeat = int(row.get(TABLE_VALUE + "number-rows-repeated", "1"))
            normalized = values[:len(COLUMNS)] + [None] * max(0, len(COLUMNS) - len(values))
            for _ in range(min(row_repeat, 10000)):
                parsed.append(normalized)

    if not parsed:
        raise ValueError('The "Main" sheet is empty')
    headers = [str(value or "").strip() for value in parsed[0]]
    if headers[:len(COLUMNS)] != COLUMNS:
        raise ValueError('The "Main" sheet columns do not match the expected collection layout')
    result = []
    for sheet_row, values in enumerate(parsed[1:], start=2):
        result.append({"sheet_row": sheet_row, **dict(zip(COLUMNS, values))})
    return result

