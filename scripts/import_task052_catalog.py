"""Import the reference workbook into a review-only UTF-8 JSON catalog.

This importer uses only Python's standard library and never edits the source XLSX.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree as ET


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_FILE = PROJECT_ROOT / "tai-lieu-goc" / "OpenGuardKids_DanhMuc_PhanLoai_240.xlsx"
OUTPUT_FILE = PROJECT_ROOT / "catalogs" / "classification_catalog_seed_240.json"
NS = {
    "main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "rel": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "pkg": "http://schemas.openxmlformats.org/package/2006/relationships",
}

HEADERS = {
    "ID": "id",
    "Tên mục": "name",
    "Loại đối tượng": "object_type",
    "Định danh (domain/process/rule)": "identifier",
    "Mã nhóm": "category_code",
    "Tên nhóm": "category_name",
    "Mô tả": "description",
    "Độ tuổi": "age_label",
    "Hành động mặc định": "suggested_action",
    "Ghi chú chính sách 6–11": "policy_note",
    "Nguồn/độ tin cậy": "source_confidence",
}


def column_number(cell_ref: str) -> int:
    letters = re.match(r"[A-Z]+", cell_ref)
    if letters is None:
        raise ValueError(f"Invalid cell reference: {cell_ref}")
    result = 0
    for char in letters.group(0):
        result = result * 26 + ord(char) - ord("A") + 1
    return result


def cell_value(cell: ET.Element, shared_strings: list[str]) -> object:
    cell_type = cell.attrib.get("t", "n")
    if cell_type == "inlineStr":
        return "".join(node.text or "" for node in cell.findall(".//main:t", NS))
    value = cell.find("main:v", NS)
    raw = value.text if value is not None else ""
    if cell_type == "s":
        return shared_strings[int(raw)]
    if cell_type == "b":
        return raw == "1"
    if cell_type in {"str", "e"}:
        return raw
    if raw == "":
        return ""
    try:
        return int(raw)
    except ValueError:
        try:
            return float(raw)
        except ValueError as exc:
            raise ValueError(f"Unrecognized typed value {raw!r}") from exc


def read_sheet(book: zipfile.ZipFile, sheet_name: str) -> list[list[object]]:
    workbook = ET.fromstring(book.read("xl/workbook.xml"))
    relationships = ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))
    targets = {item.attrib["Id"]: item.attrib["Target"] for item in relationships}
    sheet = next(
        (item for item in workbook.findall("main:sheets/main:sheet", NS)
         if item.attrib["name"] == sheet_name),
        None,
    )
    if sheet is None:
        raise ValueError(f"Workbook is missing sheet {sheet_name!r}")
    target = targets[sheet.attrib[f"{{{NS['rel']}}}id"]]
    sheet_path = str(PurePosixPath("xl") / target) if not target.startswith("/") else target.lstrip("/")
    sheet_path = str(PurePosixPath(sheet_path))
    root = ET.fromstring(book.read(sheet_path))

    shared_strings: list[str] = []
    if "xl/sharedStrings.xml" in book.namelist():
        shared_root = ET.fromstring(book.read("xl/sharedStrings.xml"))
        shared_strings = [
            "".join(node.text or "" for node in entry.findall(".//main:t", NS))
            for entry in shared_root.findall("main:si", NS)
        ]

    parsed_rows: list[list[object]] = []
    for row in root.findall("main:sheetData/main:row", NS):
        values: dict[int, object] = {}
        for cell in row.findall("main:c", NS):
            if cell.find("main:f", NS) is not None:
                raise ValueError(f"Formula found in source sheet cell {cell.attrib.get('r')}")
            values[column_number(cell.attrib["r"])] = cell_value(cell, shared_strings)
        if values:
            parsed_rows.append([values.get(index, "") for index in range(1, max(values) + 1)])
        else:
            parsed_rows.append([])
    return parsed_rows


def identifier_kind(object_type: str, identifier: str) -> str:
    prefix = identifier.partition(":")[0].casefold() if ":" in identifier else ""
    prefix_kinds = {
        "category": "category_rule",
        "pattern": "pattern_rule",
        "source": "source_reference",
        "state": "state_rule",
        "rating": "rating_rule",
    }
    if prefix in prefix_kinds:
        return prefix_kinds[prefix]
    return {"Website": "domain", "Application": "process_name", "Game": "game_title"}[object_type]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE_FILE)
    parser.add_argument("--output", type=Path, default=OUTPUT_FILE)
    args = parser.parse_args()
    source_path = args.source.resolve()
    output_path = args.output.resolve()
    if source_path == output_path:
        raise SystemExit("Source and output must be different files")

    with zipfile.ZipFile(source_path) as workbook:
        item_rows = read_sheet(workbook, "DanhMuc_240")
        policy_rows = read_sheet(workbook, "ChinhSach_6_11")
    if not item_rows:
        raise ValueError("Item sheet is empty")

    item_headers = [str(value) for value in item_rows[0]]
    if item_headers != list(HEADERS):
        raise ValueError("Item sheet headers differ from the expected source contract")

    items: list[dict[str, object]] = []
    for row_number, row in enumerate(item_rows[1:], start=2):
        values = dict(zip(item_headers, row))
        if not any(value != "" for value in values.values()):
            continue
        missing = [header for header in item_headers if values.get(header, "") == ""]
        if missing:
            raise ValueError(f"Blank source values in row {row_number}: {missing}")
        item = {field: values[source] for source, field in HEADERS.items()}
        identifier = str(item["identifier"])
        kind = identifier_kind(str(item["object_type"]), identifier)
        item["identifier_kind"] = kind
        item["normalized_identifier"] = identifier.lower().rstrip(".") if kind == "domain" else None
        item["review_status"] = "unreviewed"
        items.append(item)

    policy_headers = [str(value) for value in policy_rows[0]]
    policy_key_map = {
        "Mã nhóm": "code",
        "Tên nhóm": "name",
        "Hành động mặc định": "default_action",
        "Diễn giải": "interpretation",
        "Ghi chú triển khai": "implementation_note",
    }
    if policy_headers != list(policy_key_map):
        raise ValueError("Policy sheet headers differ from the expected source contract")
    categories: list[dict[str, object]] = []
    for row_number, row in enumerate(policy_rows[1:], start=2):
        values = dict(zip(policy_headers, row))
        if not any(value != "" for value in values.values()):
            continue
        categories.append({field: values[source] for source, field in policy_key_map.items()})

    digest = hashlib.sha256(source_path.read_bytes()).hexdigest()
    catalog = {
        "schema_version": 1,
        "catalog_id": "openguardkids-classification-seed-240",
        "approval_status": "reference_only",
        "source": {
            "filename": source_path.name,
            "sheet": "DanhMuc_240",
            "sha256": digest,
            "note": "Danh mục tham khảo do chủ dự án cung cấp; chưa được duyệt làm policy chạy thật.",
        },
        "categories": categories,
        "items": items,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Imported {len(items)} reference-only items and {len(categories)} categories.")
    print(f"Source SHA-256: {digest}")
    print(f"Output: {output_path}")


if __name__ == "__main__":
    main()
