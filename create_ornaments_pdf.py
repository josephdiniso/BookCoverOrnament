#!/usr/bin/env python3
"""Create landscape US Letter ornament sheets from a Goodreads CSV and downloaded covers.

Install requirements-pdf.txt, then run:
  python3 create_ornaments_pdf.py assets/books.csv -o assets/ornaments.pdf

The six-row layout preserves the reference's physical cover size with one-pixel row gaps.
Each book appears twice: left rotated 180 degrees, right upright.
Print at Actual Size / 100%, not Fit.
Missing or unreadable covers fail before writing; --missing-cover placeholder
explicitly substitutes labeled boxes. Existing output files are never replaced.
Embedded images are capped at 600 dpi and JPEG-compressed; originals are untouched.
"""

import argparse
import csv
from io import BytesIO
from pathlib import Path
import sys

from PIL import Image, ImageOps
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from download_covers import filename


COVER_WIDTH = 57.6
COVER_HEIGHT = 86.4
PAIR_GAP = 7.2
ROW_PITCH = COVER_HEIGHT + 72 / 96  # One pixel at 96 dpi, converted to points.
LEFT_MARGIN = 26.4
TOP_MARGIN = 28.8
ROWS_PER_PAGE = 6
COVER_EXTENSIONS = (".jpg", ".png", ".gif", ".webp")


def load_books(csv_path, cover_dir, missing_cover):
    with csv_path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames or "Title" not in reader.fieldnames:
            raise ValueError("CSV must have a Title column.")
        rows = list(reader)
    if not rows:
        raise ValueError("CSV contains no books.")

    books = []
    failures = []
    for number, row in enumerate(rows, 1):
        title = row.get("Title")
        if not title or not title.strip():
            raise ValueError(f"CSV record {number} has an empty Title.")
        image = None
        try:
            stem = filename(title)
            path = next(
                (cover_dir / (stem + ext) for ext in COVER_EXTENSIONS
                 if (cover_dir / (stem + ext)).is_file()),
                None,
            )
            if path is None:
                raise ValueError(f"No cover found for {title!r} ({stem}).")
            with Image.open(path) as original:
                original.load()
                printable = ImageOps.exif_transpose(original).convert("RGBA")
                printable.thumbnail((480, 720), getattr(Image, "Resampling", Image).LANCZOS)
                background = Image.new("RGB", printable.size, "white")
                background.paste(printable, mask=printable.getchannel("A"))
                encoded = BytesIO()
                background.save(encoded, format="JPEG", quality=95, optimize=True)
                encoded.seek(0)
                image = ImageReader(encoded)
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            failures.append(f"Record {number}, {title!r}: {error}")
        books.append((title, image))

    if failures and missing_cover == "error":
        raise ValueError(
            "Missing or unreadable covers; no PDF written:\n"
            + "\n".join(failures)
            + "\nDownload the covers or use --missing-cover placeholder."
        )
    return books, failures


def wrapped_title(title, width, font_size):
    lines = []
    line = ""
    for character in title:
        if line and stringWidth(line + character, "Helvetica", font_size) > width:
            lines.append(line)
            line = ""
        line += character
    if line:
        lines.append(line)
    return lines


def draw_cover(pdf, title, image):
    if image is not None:
        # The reference stretches every cover to the same rectangle.
        pdf.drawImage(image, 0, 0, width=COVER_WIDTH, height=COVER_HEIGHT)
        return
    pdf.setStrokeColorRGB(0.45, 0.45, 0.45)
    pdf.rect(0, 0, COVER_WIDTH, COVER_HEIGHT)
    pdf.setFont("Helvetica-Bold", 5)
    pdf.drawCentredString(COVER_WIDTH / 2, COVER_HEIGHT - 9, "MISSING COVER")
    pdf.setFont("Helvetica", 5)
    lines = wrapped_title(title, COVER_WIDTH - 8, 5)
    for index, line in enumerate(lines[:11]):
        if index == 10 and len(lines) > 11:
            line = line[:-3] + "..."
        pdf.drawString(4, COVER_HEIGHT - 19 - index * 6, line)


def build_pdf(books):
    output = BytesIO()
    page_size = landscape(letter)
    pdf = canvas.Canvas(output, pagesize=page_size, pageCompression=1)
    pdf.setTitle("Book cover ornaments")
    pdf.setAuthor("")
    pdf.setSubject(
        f"{len(books)} books; two cover copies per book; "
        f"{ROWS_PER_PAGE} books per landscape Letter page; left copies rotated 180 degrees"
    )
    _, page_height = page_size
    for offset in range(0, len(books), ROWS_PER_PAGE):
        for row_index, (title, image) in enumerate(books[offset:offset + ROWS_PER_PAGE]):
            bottom = page_height - TOP_MARGIN - COVER_HEIGHT - row_index * ROW_PITCH
            pdf.saveState()
            pdf.translate(LEFT_MARGIN, bottom)
            pdf.translate(COVER_WIDTH, COVER_HEIGHT)
            pdf.rotate(180)
            draw_cover(pdf, title, image)
            pdf.restoreState()
            pdf.saveState()
            pdf.translate(LEFT_MARGIN + COVER_WIDTH + PAIR_GAP, bottom)
            draw_cover(pdf, title, image)
            pdf.restoreState()
        pdf.showPage()
    pdf.save()
    return output.getvalue()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv", type=Path, help="Filtered Goodreads CSV, in desired print order")
    parser.add_argument("--cover-dir", type=Path, default=Path("assets/BookCovers"))
    parser.add_argument("-o", "--output", type=Path, default=Path("assets/ornaments.pdf"))
    parser.add_argument("--missing-cover", choices=("error", "placeholder"), default="error")
    args = parser.parse_args(argv)
    try:
        if args.output.exists():
            raise ValueError(f"Output already exists; choose a new filename: {args.output}")
        if not args.cover_dir.is_dir():
            raise ValueError(f"Cover directory does not exist: {args.cover_dir}")
        books, failures = load_books(args.csv, args.cover_dir, args.missing_cover)
        data = build_pdf(books)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as destination:
            destination.write(data)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Error: {error}\n")
    for failure in failures:
        print(f"Warning: {failure}", file=sys.stderr)
    pages = (len(books) + ROWS_PER_PAGE - 1) // ROWS_PER_PAGE
    print(f"Created {args.output}: {len(books)} books, {2 * len(books)} cover copies, "
          f"{pages} landscape Letter pages, {len(failures)} placeholders.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
