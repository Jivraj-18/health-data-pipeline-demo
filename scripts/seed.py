"""The made-up data as CSV files, used only to rebuild the source databases.

    python scripts/seed.py export     write seed/ from generate_history.py
    python scripts/seed.py load       empty the source databases and load seed/

The table designs are in sources/hospital/schema.sql and
sources/insurance/schema.sql.
"""

import csv
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import generate_history as history

SEED = Path(__file__).resolve().parent.parent / "seed"


def columns(table):
    return [name.strip() for name in history.COLUMNS[table].split(",")]


def path(table):
    system, name = table.split(".")
    return SEED / system / f"{name}.csv"


def export():
    rows, _ = history.generate()
    for table, data in rows.items():
        path(table).parent.mkdir(parents=True, exist_ok=True)
        with open(path(table), "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(columns(table))
            writer.writerows([["" if value is None else value for value in row] for row in data])
        print(f"{path(table).relative_to(SEED.parent)}: {len(data):,} rows")


def convert(column, text):
    """Turn CSV text back into the type the database expects. Blank means NULL."""
    if text == "":
        return None
    if column.endswith("_at"):
        return datetime.fromisoformat(text)
    if column.endswith("_date") or column in ("coverage_start", "coverage_end"):
        return date.fromisoformat(text)
    if column.endswith("_amount") or column == "monthly_premium":
        return Decimal(text)
    if column == "beds":
        return int(text)
    return text


def read():
    rows = {}
    for table in history.COLUMNS:
        with open(path(table), newline="", encoding="utf-8") as file:
            reader = csv.reader(file)
            names = next(reader)
            if names != columns(table):
                raise SystemExit(f"{path(table)} doesn't have the expected columns")
            rows[table] = [tuple(convert(n, v) for n, v in zip(names, row)) for row in reader]
    return rows


if __name__ == "__main__":
    if sys.argv[1:] == ["export"]:
        export()
    elif sys.argv[1:] == ["load"]:
        history.load(read(), reset=True)
    else:
        raise SystemExit("Usage: python scripts/seed.py export|load")
