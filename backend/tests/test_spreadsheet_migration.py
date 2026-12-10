from io import BytesIO
from xml.sax.saxutils import escape
from zipfile import ZipFile

from app.services.spreadsheet_migration import (
    COLUMNS,
    normalize_condition,
    normalize_system,
    prepare_migration,
    read_main_sheet,
)


def _ods_cell(value, value_type="string"):
    if value_type == "boolean":
        return (
            '<table:table-cell office:value-type="boolean" '
            f'office:boolean-value="{str(value).lower()}"/>'
        )
    if value_type == "float":
        return f'<table:table-cell office:value-type="float" office:value="{escape(str(value))}"/>'
    return (
        f'<table:table-cell office:value-type="string">'
        f'<text:p>{escape(str(value))}</text:p></table:table-cell>'
    )


def _ods_file():
    header = "".join(_ods_cell(value) for value in COLUMNS)
    values = ["1", "Example Game", "Megadrive", "Publisher", True, False] + [None] * 27
    cells = []
    for value in values:
        if value is None:
            cells.append("<table:table-cell/>")
        elif isinstance(value, bool):
            cells.append(_ods_cell(value, "boolean"))
        else:
            cells.append(_ods_cell(value))
    xml = f'''<?xml version="1.0" encoding="UTF-8"?>
    <office:document-content
      xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
      xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
      xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">
      <office:body><office:spreadsheet>
        <table:table table:name="Main">
          <table:table-row>{header}</table:table-row>
          <table:table-row>{''.join(cells)}</table:table-row>
        </table:table>
      </office:spreadsheet></office:body>
    </office:document-content>'''
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        archive.writestr("content.xml", xml)
    return output.getvalue()


def test_reads_main_sheet_from_ods():
    rows = read_main_sheet(_ods_file())
    assert len(rows) == 1
    assert rows[0]["Name"] == "Example Game"
    assert rows[0]["Box"] is True
    assert rows[0]["Manual"] is False


def test_normalizes_system_and_condition_names():
    assert normalize_system("Megadrive") == "Mega Drive"
    assert normalize_system("NeoGeo MVS") == "Neo Geo MVS"
    assert normalize_system("Gane Gear") == "Game Gear"
    assert normalize_condition("Very Good") == "Very good"


def test_skips_unknown_system_and_resolves_duplicate_numbers():
    rows = [
        {
            "sheet_row": 2, "Code": "765", "Name": "First", "System": "Megadrive",
            "Type": "Action", "Year": "1900", "Condition": "Very Good",
            "Media": "CD-ROM", "Area": "E", "Preço": "2.4900000000000002",
            "Dateof": "2019-01-02", "UltimaAudit": "2020-01-01",
        },
        {
            "sheet_row": 3, "Code": "315", "Name": "Second", "System": "NeoGeo MVS",
            "Type": "HARDWARE", "Media": "HW-Controller", "Area": "J",
        },
        {
            "sheet_row": 4, "Code": "1", "Name": "Third", "System": "Saturn",
            "Type": "Action",
        },
        {
            "sheet_row": 5, "Code": "765", "Name": "Duplicate", "System": "Saturn",
            "Type": "Action",
        },
        {
            "sheet_row": 6, "Code": "1166", "Name": "Excluded", "System": "##############",
        },
    ]
    prepared = prepare_migration(rows)
    assert prepared["source_count"] == 5
    assert prepared["import_count"] == 4
    assert prepared["skipped_count"] == 1
    assert prepared["rows"][0]["entry_number"] == 765
    assert prepared["rows"][1]["entry_number"] == 315
    assert prepared["rows"][2]["entry_number"] == 1
    assert prepared["rows"][3]["entry_number"] == 2
    assert prepared["rows"][0]["normalized_system"] == "Mega Drive"
    assert prepared["rows"][0]["normalized_condition"] == "Very good"
    assert prepared["rows"][0]["normalized_release_year"] is None
    assert len(prepared["year_adjustments"]) == 1
    assert prepared["rows"][1]["normalized_type"] == ("HARDWARE", "PERIPHERAL_CONTROLLER")
    assert prepared["skipped"][0]["sheet_row"] == 6


def test_na_values_are_not_treated_as_present_content():
    rows = [{
        "sheet_row": 2, "Code": "1", "Name": "Example", "System": "Saturn",
        "Type": "Action", "Box": "N/A", "Area": "N/A", "Media": "N/A",
    }]
    prepared = prepare_migration(rows)
    row = prepared["rows"][0]
    assert row["normalized_region"] is None
    assert row["normalized_media"] is None
    assert row["normalized_genre"] == "Action"
