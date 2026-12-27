"""Check submission file links and PDF structure without launching a viewer."""
from pathlib import Path
import json
import re
from urllib.parse import unquote, urlsplit

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SUB = ROOT / "submission"


def main():
    docs = [ROOT / "README.md", ROOT / "tableau/README.md",
            ROOT / "tableau/NATIVE_WORKBOOK_STATUS.md", *SUB.glob("*.md")]
    missing = []
    count = 0
    for doc in docs:
        for link in re.findall(r"!?\[[^\]]*\]\(([^)\s]+)\)", doc.read_text(encoding="utf-8")):
            parsed = urlsplit(link)
            if parsed.scheme or link.startswith("#"):
                continue
            count += 1
            target = (doc.parent / unquote(parsed.path)).resolve()
            if not target.exists():
                missing.append(f"{doc.relative_to(ROOT)}: {link}")
    assert not missing, missing
    pdfs = {}
    for name in ["CFO_Memo", "Final_Analysis_Report"]:
        data = (SUB / (name + ".pdf")).read_bytes()
        assert data.startswith(b"%PDF")
        pages = len(re.findall(rb"/Type\s*/Page\b", data))
        boxes = re.findall(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]", data)
        assert pages > 0 and boxes
        assert all(abs(float(w)-595.28) < 3 and abs(float(h)-841.89) < 3 for w, h in boxes)
        if name == "CFO_Memo":
            assert pages == 1
        pdfs[name] = {"pages": pages, "size": "A4", "bytes": len(data),
                      "image_objects": len(re.findall(rb"/Subtype\s*/Image\b", data))}
    answers = pd.read_csv(SUB / "answers.csv")
    assert answers.question_number.tolist() == [f"Q{i}" for i in range(1, 13)]
    assert answers.final_answer.notna().all()
    result = {"local_links_checked": count, "missing_links": missing,
              "answer_rows": len(answers), "pdfs": pdfs}
    (SUB / "validation_summary.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
