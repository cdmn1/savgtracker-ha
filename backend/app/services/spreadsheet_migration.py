from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import date, datetime
from io import BytesIO
from typing import Any
from zipfile import BadZipFile, ZipFile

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
    "gameking": "GameKing",
    "photocd": "Photo CD",
    "amiga cd 32": "Amiga CD32",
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
    text_value = "\n".join(item for item in paragraphs if item)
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




def _text(value: Any) -> str | None:
    if value is None or isinstance(value, bool):
        return None
    result = str(value).strip()
    if not result or result.casefold() in {"n/a", "na", "n.a.", "none", "null"}:
        return None
    return result


def _number(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return None


def _year(value: Any) -> int | None:
    number = _number(value)
    return number if number is not None and 1950 <= number <= 2200 else None


def normalize_system(value: Any) -> str | None:
    name = _text(value)
    if not name:
        return None
    return SYSTEM_RENAMES.get(name.casefold(), name)


def normalize_condition(value: Any) -> str | None:
    name = _text(value)
    if not name:
        return None
    known = {
        "sealed": "Sealed", "mint": "Mint", "very good": "Very good",
        "good": "Good", "reasonable": "Reasonable", "poor": "Poor",
        "terrible": "Terrible",
    }
    return known.get(name.casefold(), name)


def normalize_media(value: Any) -> str | None:
    name = _text(value)
    if not name or name.casefold().startswith("hw-") or name.casefold().startswith("hw "):
        return None
    return MEDIA_RENAMES.get(name.casefold(), name)


def region_details(value: Any) -> tuple[str, str] | None:
    code = _text(value)
    if not code:
        return None
    if code in REGION_DEFAULTS:
        return REGION_DEFAULTS[code]
    return code, REGION_LABELS.get(code, code)


def classify_item_type(row: dict[str, Any]) -> tuple[str, str]:
    media = (_text(row.get("Media")) or "").casefold()
    source_type = (_text(row.get("Type")) or "").strip()
    if source_type.casefold() == "hardware" or media in HARDWARE_TYPES:
        return "HARDWARE", HARDWARE_TYPES.get(media, "OTHER")
    return "SOFTWARE", "OTHER"


def _date(value: Any) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raw = str(value).strip()
    if not raw or raw.casefold() in {"n/a", "na", "none"}:
        return None
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        for pattern in ("%d/%m/%Y", "%m/%d/%Y", "%Y/%m/%d"):
            try:
                return datetime.strptime(raw, pattern).date()
            except ValueError:
                continue
    return None


def _price(value: Any) -> str | None:
    if value in (None, ""):
        return None
    try:
        amount = float(str(value).replace(",", ".").strip())
    except (TypeError, ValueError):
        return None
    return f"{amount:.2f}"


def prepare_migration(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Normalize source rows and calculate skipped rows and item-number conflicts."""
    included: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for row in rows:
        system = _text(row.get("System"))
        if system and "#" in system:
            skipped.append({
                "sheet_row": row["sheet_row"],
                "source_code": _text(row.get("Code")),
                "name": _text(row.get("Name")),
                "reason": "System value is ##########",
            })
            continue
        name = _text(row.get("Name"))
        if not name:
            skipped.append({
                "sheet_row": row["sheet_row"],
                "source_code": _text(row.get("Code")),
                "name": None,
                "reason": "Missing item name",
            })
            continue
        normalized_purchase_date = _date(row.get("Dateof"))
        normalized_audit_date = _date(row.get("UltimaAudit"))
        included.append({
            **row,
            "normalized_system": normalize_system(system),
            "normalized_condition": normalize_condition(row.get("Condition")),
            "normalized_media": normalize_media(row.get("Media")),
            "normalized_region": region_details(row.get("Area")),
            "normalized_type": classify_item_type(row),
            "normalized_genre": (
                _text(row.get("Type"))
                if (_text(row.get("Type")) or "").casefold() != "hardware"
                else None
            ),
            "normalized_price": _price(row.get("Preço")),
            "normalized_release_year": _year(row.get("Year")),
            "normalized_purchase_date": (
                normalized_purchase_date.isoformat()
                if normalized_purchase_date else None
            ),
            "normalized_audit_date": (
                normalized_audit_date.isoformat()
                if normalized_audit_date else None
            ),
        })

    used_numbers = {
        number for number in (_number(row.get("Code")) for row in included)
        if number is not None and number > 0
    }
    conflicts: list[dict[str, Any]] = []
    seen: set[int] = set()
    for row in included:
        source_number = _number(row.get("Code"))
        if source_number is None or source_number < 1:
            candidate = 1
            while candidate in used_numbers or candidate in seen:
                candidate += 1
            row["entry_number"] = candidate
            seen.add(candidate)
            conflicts.append({
                "sheet_row": row["sheet_row"],
                "source_code": _text(row.get("Code")),
                "assigned_number": candidate,
                "name": _text(row.get("Name")),
                "reason": "Missing or invalid source item number",
            })
        elif source_number in seen:
            candidate = 1
            while candidate in used_numbers or candidate in seen:
                candidate += 1
            row["entry_number"] = candidate
            seen.add(candidate)
            conflicts.append({
                "sheet_row": row["sheet_row"],
                "source_code": source_number,
                "assigned_number": candidate,
                "name": _text(row.get("Name")),
                "reason": "Duplicate source item number",
            })
        else:
            row["entry_number"] = source_number
            seen.add(source_number)

    year_adjustments = [
        {
            "sheet_row": row["sheet_row"],
            "source_year": _text(row.get("Year")),
            "name": _text(row.get("Name")),
            "reason": "Release year is outside the supported 1950–2200 range; imported as unset",
        }
        for row in included
        if _text(row.get("Year")) and _year(row.get("Year")) is None
    ]

    return {
        "rows": included,
        "skipped": skipped,
        "number_adjustments": conflicts,
        "year_adjustments": year_adjustments,
        "source_count": len(rows),
        "import_count": len(included),
        "skipped_count": len(skipped),
        "system_names": sorted({
            row["normalized_system"] for row in included if row["normalized_system"]
        }),
    }
