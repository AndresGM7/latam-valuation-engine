"""Build data/reference/industry_margins_emerging.json from Damodaran's industry files.

Usage:
    python scripts/import_industry_margins.py marginemerg.xls wcdataemerg.xls

The two workbooks are downloaded by hand from
https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datacurrent.html
("Operating and Net Margins" and "Working Capital Requirements", emerging
markets). They are not stored in this repository; only the ratios below are.

Every ratio is an aggregate over the listed companies of the industry (sum of
the numerator over sum of revenue), not a median, and listed companies are not
small businesses. The file is a reference class to read a plan against, never a
default input.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

import xlrd

OUT = Path(__file__).resolve().parents[1] / "data" / "reference" / "industry_margins_emerging.json"
SHEET = "Industry Averages"
HEADER_ROW = "Industry Name"
MARGIN_COLUMNS = {
    "gross_margin": "Gross Margin",
    "net_margin": "Net Margin",
    "operating_margin": "Pre-tax Unadjusted Operating Margin",
}
WORKING_CAPITAL_COLUMNS = {
    "receivables_to_sales": "Acc Rec/ Sales",
    "inventory_to_sales": "Inventory/Sales",
    "payables_to_sales": "Acc Pay/ Sales",
}


def read(path: Path, columns: dict[str, str]) -> tuple[str, dict[str, dict[str, float | int | None]]]:
    book = xlrd.open_workbook(str(path))
    sheet = book.sheet_by_name(SHEET)
    if sheet.cell_value(0, 0) != "Date updated:":
        raise SystemExit(f"{path.name}: unexpected layout (A1 is {sheet.cell_value(0, 0)!r})")
    updated = xlrd.xldate_as_datetime(sheet.cell_value(0, 1), book.datemode).date().isoformat()
    header = next(r for r in range(sheet.nrows) if sheet.cell_value(r, 0) == HEADER_ROW)
    names = [str(v).strip() for v in sheet.row_values(header)]
    index = {}
    for key, label in columns.items():
        if label not in names:
            raise SystemExit(f"{path.name}: column {label!r} not found in {names}")
        index[key] = names.index(label)
    rows: dict[str, dict[str, float | int | None]] = {}
    for r in range(header + 1, sheet.nrows):
        name = str(sheet.cell_value(r, 0)).strip()
        if not name or name.startswith("Total Market"):
            continue
        row: dict[str, float | int | None] = {"firms": int(sheet.cell_value(r, 1))}
        for key, column in index.items():
            value = sheet.cell_value(r, column)
            row[key] = float(value) if isinstance(value, (int, float)) else None
        rows[name] = row
    return updated, rows


def main(margin_path: Path, working_capital_path: Path) -> None:
    margin_date, margins = read(margin_path, MARGIN_COLUMNS)
    wc_date, working_capital = read(working_capital_path, WORKING_CAPITAL_COLUMNS)
    if set(margins) != set(working_capital):
        raise SystemExit("the two workbooks do not list the same industries")
    industries = {}
    for name in sorted(margins):
        if margins[name]["firms"] != working_capital[name]["firms"]:
            raise SystemExit(f"{name}: the two workbooks disagree on the number of firms")
        industries[name] = {**margins[name], **{k: v for k, v in working_capital[name].items() if k != "firms"}}
    record = {
        "description": (
            "Aggregate ratios of listed companies in emerging markets, by industry. "
            "Reference class only: not small businesses, not medians, not defaults."
        ),
        "publisher": "Aswath Damodaran, NYU Stern",
        "files": {
            margin_path.name: {"date_updated": margin_date, "sha256": hashlib.sha256(margin_path.read_bytes()).hexdigest()},
            working_capital_path.name: {
                "date_updated": wc_date, "sha256": hashlib.sha256(working_capital_path.read_bytes()).hexdigest(),
            },
        },
        "columns": {**MARGIN_COLUMNS, **WORKING_CAPITAL_COLUMNS},
        "generated_by": "scripts/import_industry_margins.py",
        "generated_on": dt.date.today().isoformat(),
        "industries": industries,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(industries)} industries; margins {margin_date}, working capital {wc_date})")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]), Path(sys.argv[2]))
