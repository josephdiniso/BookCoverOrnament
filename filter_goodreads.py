#!/usr/bin/env python3
"""Keep books read in a given year and all currently-reading books."""

import argparse
import csv
from datetime import datetime
from pathlib import Path
import sys


def select_rows(rows, year):
    selected = []
    for line, row in enumerate(rows, 2):
        shelf = row["Exclusive Shelf"].strip().lower()
        if shelf == "currently-reading":
            selected.append(row)
        elif shelf == "read":
            value = row["Date Read"].strip()
            if not value:
                continue
            try:
                read_date = datetime.strptime(value, "%Y/%m/%d").date()
            except ValueError as error:
                raise ValueError(f"CSV record {line}: invalid Date Read {value!r}; expected YYYY/MM/DD.") from error
            if read_date.year == year:
                selected.append(row)
    return selected


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="Original Goodreads library export")
    parser.add_argument("year", type=int, help="Year to select, e.g. 2026")
    parser.add_argument("-o", "--output", type=Path, help="Default: INPUT_YEAR.csv; never overwrites existing files")
    args = parser.parse_args(argv)
    if not 1 <= args.year <= 9999:
        parser.error("Year must be between 1 and 9999.")
    output = args.output or args.csv.with_name(f"{args.csv.stem}_{args.year}.csv")
    try:
        if output.resolve() == args.csv.resolve():
            raise ValueError("Output must not overwrite the original export.")
        if output.exists():
            raise FileExistsError(f"Output already exists: {output}. Choose another path with --output.")
        with args.csv.open(newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f, strict=True)
            columns = reader.fieldnames
            missing = {"Exclusive Shelf", "Date Read"} - set(columns or [])
            if missing:
                raise ValueError(f"Missing CSV columns: {', '.join(sorted(missing))}")
            rows = list(reader)
        for line, row in enumerate(rows, 2):
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"CSV record {line} does not match the header.")
        selected = select_rows(rows, args.year)
        with output.open("x", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=columns)
            writer.writeheader()
            writer.writerows(selected)
        current = sum(row["Exclusive Shelf"].strip().lower() == "currently-reading" for row in selected)
        print(f"Saved {len(selected)} books to {output}: {len(selected) - current} read in {args.year}, {current} currently reading.")
    except (OSError, ValueError, csv.Error) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
