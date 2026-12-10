from __future__ import annotations

from datetime import date, datetime
from io import BytesIO
from typing import Any

from odf.namespaces import OFFICE, TABLE
from odf.opendocument import load
from odf.table import CoveredTableCell, Table, TableCell, TableRow
from odf import teletype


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


def _cell_value(cell: Any) -> Any:
    value_type = cell.getAttributeNS(OFFICE, "value-type")
    if value_type == "boolean":
        return cell.getAttributeNS(OFFICE, "boolean-value") == "true"
    if value_type == "date":
        raw_date = cell.getAttributeNS(OFFICE, "date-value")
        return raw_date[:10] if raw_date else None
    if value_type in {"float", "currency", "percentage"}:
        raw = cell.getAttributeNS(OFFICE, "value")
        return raw if raw is not None else teletype.extractText(cell).strip() or None
    text = teletype.extractText(cell).strip()
    if text:
        return text
    raw = cell.getAttributeNS(OFFICE, "value")
    return raw if raw not in (None, "") else None


def read_main_sheet(payload: bytes) -> list[dict[str, Any]]:
    """Read the named Main sheet from an ODS file without loading blank columns."""
    try:
        document = load(BytesIO(payload))
    except Exception as exc:
        raise ValueError("The uploaded file is not a readable OpenDocument spreadsheet") from exc
    tables = document.spreadsheet.getElementsByType(Table)
    sheet = next((item for item in tables if item.getAttribute("name") == "Main"), None)
    if sheet is None:
        raise ValueError('The spreadsheet does not contain a sheet named "Main"')

    rows = sheet.getElementsByType(TableRow)
    parsed: list[list[Any]] = []
    for row in rows:
        values: list[Any] = []
        cells = [
            child for child in row.childNodes
            if getattr(child, "qname", None) in {
                ("urn:oasis:names:tc:opendocument:xmlns:table:1.0", "table-cell"),
                ("urn:oasis:names:tc:opendocument:xmlns:table:1.0", "covered-table-cell"),
            }
        ]
        for cell in cells:
            repeated = int(cell.getAttributeNS(TABLE, "number-columns-repeated") or 1)
            cell_value = _cell_value(cell) if isinstance(cell, (TableCell, CoveredTableCell)) else None
            for _ in range(min(repeated, len(COLUMNS) - len(values))):
                values.append(cell_value)
            if len(values) >= len(COLUMNS):
                break
        if any(value not in (None, "") for value in values):
            parsed.append(values[:len(COLUMNS)] + [None] * max(0, len(COLUMNS) - len(values)))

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
    if value is None:
        return None
    result = str(value).strip()
    return result or None


def normalize_system(value: Any) -> str | None:
    name = _text(value)
    if not name:
        return None
    key = name.casefold()
    return SYSTEM_RENAMES.get(key, name)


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
        code = HARDWARE_TYPES.get(media, "OTHER")
        return "HARDWARE", code
    return "SOFTWARE", "OTHER"


def _boolean_status(value: Any) -> str:
    if value is True:
        return "yes"
    if value is False:
        return "no"
    if _text(value):
        return "yes"
    return "na"


def _date(value: Any) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raw = str(value).strip()
    if not raw:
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


def _number(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        number = int(float(str(value).strip()))
    except (TypeError, ValueError):
        return None
    return number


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
        included.append({
            **row,
            "normalized_system": normalize_system(system),
            "normalized_condition": normalize_condition(row.get("Condition")),
            "normalized_media": normalize_media(row.get("Media")),
            "normalized_region": region_details(row.get("Area")),
            "normalized_type": classify_item_type(row),
            "normalized_genre": _text(row.get("Type")) if _text(row.get("Type", "")).casefold() != "hardware" else None,
            "normalized_price": _price(row.get("Preço")),
            "normalized_purchase_date": _date(row.get("Dateof")),
            "normalized_audit_date": _date(row.get("UltimaAudit")),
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
                "reason": "Duplicate source item number",
            })
        else:
            row["entry_number"] = source_number
            seen.add(source_number)

    return {
        "rows": included,
        "skipped": skipped,
        "number_adjustments": conflicts,
        "source_count": len(rows),
        "import_count": len(included),
        "skipped_count": len(skipped),
        "system_names": sorted({row["normalized_system"] for row in included if row["normalized_system"]}),
    }
