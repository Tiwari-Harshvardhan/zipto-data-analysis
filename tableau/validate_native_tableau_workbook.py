from __future__ import annotations

import json
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


TABLEAU_ROOT = Path(__file__).resolve().parent
TWB_PATH = TABLEAU_ROOT / "Zippto_Night_Owl.twb"
TWBX_PATH = TABLEAU_ROOT / "Zippto_Night_Owl.twbx"


def validate_twb(path: Path) -> dict:
    tree = ET.parse(path)
    root = tree.getroot()
    attrs = dict(root.attrib)
    return {
        "path": str(path),
        "root_tag": root.tag,
        "original_version": attrs.get("original-version"),
        "source_build": attrs.get("source-build"),
        "source_platform": attrs.get("source-platform"),
        "version": attrs.get("version"),
        "datasource_count": len(root.findall("./datasources/datasource")),
        "worksheet_count": len(root.findall("./worksheets/worksheet")),
        "dashboard_count": len(root.findall("./dashboards/dashboard")),
        "dashboard_names": [
            dashboard.attrib.get("name")
            for dashboard in root.findall("./dashboards/dashboard")
        ],
    }


def validate_twbx(path: Path) -> dict:
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        twb_names = [name for name in names if name.lower().endswith(".twb")]
        if not twb_names:
            raise ValueError("TWBX does not contain a .twb workbook")
        twb_name = twb_names[0]
        with archive.open(twb_name) as workbook_file:
            root = ET.fromstring(workbook_file.read())
        return {
            "path": str(path),
            "entries": len(names),
            "embedded_twb": twb_name,
            "root_tag": root.tag,
            "dashboard_count": len(root.findall("./dashboards/dashboard")),
        }


def main() -> None:
    result = {
        "twb": None,
        "twbx": None,
        "ready": False,
    }
    if TWB_PATH.is_file():
        result["twb"] = validate_twb(TWB_PATH)
        result["ready"] = (
            result["twb"]["root_tag"] == "workbook"
            and result["twb"]["source_build"] is not None
            and result["twb"]["dashboard_count"] == 4
        )
    if TWBX_PATH.is_file():
        result["twbx"] = validate_twbx(TWBX_PATH)

    (TABLEAU_ROOT / "native_workbook_validation.json").write_text(
        json.dumps(result, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
