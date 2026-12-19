#!/usr/bin/env python3
"""Download covers from a Goodreads CSV, preferring ISBN lookups."""

import argparse
import csv
from pathlib import Path
import re
import time

from download_cover import CoverParser, fetch, image_extension, normalize_isbn


def filename(title):
    while re.search(r"\([^()]*\)", title):
        title = re.sub(r"\([^()]*\)", "", title)
    name = re.sub(r"[^\w-]+", "_", title).strip("_")
    if not name:
        raise ValueError(f"Title has no usable filename: {title!r}")
    return name


def candidates(row):
    seen = set()
    for column in ("ISBN", "ISBN13"):
        try:
            isbn = normalize_isbn(row.get(column, ""))
        except ValueError:
            continue
        if isbn not in seen:
            seen.add(isbn)
            yield f"https://www.goodreads.com/book/isbn/{isbn}"
    book_id = row["Book Id"]
    if not re.fullmatch(r"[0-9]+", book_id):
        raise ValueError(f"Invalid Goodreads ID: {book_id!r}")
    yield f"https://www.goodreads.com/book/show/{book_id}"


def download(row, folder):
    stem = filename(row["Title"])
    for extension in (".jpg", ".png", ".gif", ".webp"):
        existing = folder / (stem + extension)
        if existing.exists():
            if image_extension(existing.read_bytes()) != extension:
                raise ValueError(f"Existing file has an unexpected format: {existing}")
            return existing.name, "existing", ""
    errors = []
    for page in candidates(row):
        time.sleep(1)
        try:
            parser = CoverParser()
            parser.feed(fetch(page).decode("utf-8"))
            if not parser.cover:
                raise ValueError("No cover metadata")
            if "nophoto" in parser.cover.lower():
                raise ValueError("Placeholder cover")
            data = fetch(parser.cover)
            path = folder / (stem + image_extension(data))
            with path.open("xb") as f:
                f.write(data)
            return path.name, page, parser.cover
        except (OSError, ValueError) as error:
            errors.append(f"{page}: {error}")
    raise ValueError("; ".join(errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", type=Path, default=Path("assets/goodreads_library_export_2026.csv"))
    parser.add_argument("--output-dir", type=Path, default=Path("assets/BookCovers"))
    parser.add_argument("--report", type=Path, default=Path("assets/cover_downloads.csv"))
    args = parser.parse_args()
    with args.csv.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    names = [filename(row["Title"]).casefold() for row in rows]
    if len(set(names)) != len(names):
        parser.error("Titles produce duplicate filenames; resolve duplicates before downloading.")
    if args.report.resolve() == args.csv.resolve():
        parser.error("The report must not overwrite the input CSV.")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    failures = 0
    with args.report.open("w", newline="", encoding="utf-8") as f:
        report = csv.writer(f)
        report.writerow(["Book Id", "Title", "File", "Lookup", "Cover URL", "Error"])
        for index, row in enumerate(rows, 1):
            try:
                name, lookup, url = download(row, args.output_dir)
                report.writerow([row["Book Id"], row["Title"], name, lookup, url, ""])
                print(f"[{index}/{len(rows)}] {name}", flush=True)
            except (OSError, ValueError) as error:
                failures += 1
                report.writerow([row["Book Id"], row["Title"], "", "", "", str(error)])
                print(f"[{index}/{len(rows)}] FAILED: {row['Title']}: {error}", flush=True)
            f.flush()
    print(f"Finished: {len(rows) - failures}/{len(rows)} covers; {failures} failures.", flush=True)
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
