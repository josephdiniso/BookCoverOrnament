#!/usr/bin/env python3
"""Download a book cover using a Goodreads book ID or an ISBN."""

import argparse
from html.parser import HTMLParser
from pathlib import Path
import re
import sys
from urllib.error import URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen


class CoverParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cover = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("property") == "og:image":
            self.cover = attrs.get("content")


def fetch(url):
    if urlparse(url).scheme != "https":
        raise ValueError("Cover URLs must use HTTPS.")
    request = Request(url, headers={"User-Agent": "Mozilla/5.0 (BookCoverDownloader/1.0)"})
    with urlopen(request, timeout=30) as response:
        data = response.read(20 * 1024 * 1024 + 1)
    if len(data) > 20 * 1024 * 1024:
        raise ValueError("Response exceeds the 20 MiB download limit.")
    return data


def normalize_isbn(value, isbn13=False):
    value = value.strip()
    if value.startswith('="') and value.endswith('"'):
        value = value[2:-1]
    value = re.sub(r"[\s-]", "", value).upper()
    if re.fullmatch(r"\d{13}", value):
        return value
    if not isbn13 and re.fullmatch(r"\d{9}[\dX]", value):
        return value
    raise ValueError("Provide a 13-digit ISBN or a 10-character ISBN (with --isbn).")


def cover_url(book_id=None, isbn=None):
    if isbn is not None:
        # Without default=false, a missing cover returns a blank placeholder.
        return f"https://covers.openlibrary.org/b/isbn/{isbn}-L.jpg?default=false"
    page_url = f"https://www.goodreads.com/book/show/{book_id}"
    parser = CoverParser()
    parser.feed(fetch(page_url).decode("utf-8"))
    if not parser.cover:
        raise ValueError("No Goodreads cover found. Try the book's ISBN instead.")
    return urljoin(page_url, parser.cover)


def image_extension(data):
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return ".webp"
    raise ValueError("The server did not return a supported image (JPEG, PNG, GIF, WebP).")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    identifiers = parser.add_mutually_exclusive_group(required=True)
    identifiers.add_argument("--bookId", "--book-id", dest="book_id", help="Goodreads book ID")
    identifiers.add_argument("--isbn", help="ISBN-10 or ISBN-13; hyphens are accepted")
    identifiers.add_argument("--isbn13", help="ISBN-13")
    parser.add_argument("-o", "--output", type=Path, help="Output filename (default: assets/IDENTIFIER.EXT); never overwrites")
    args = parser.parse_args(argv)
    try:
        isbn = None
        if args.book_id is not None:
            if not re.fullmatch(r"[0-9]+", args.book_id):
                raise ValueError("Goodreads book ID must contain only digits.")
            name = f"goodreads-{args.book_id}"
        else:
            isbn = normalize_isbn(
                args.isbn13 if args.isbn13 is not None else args.isbn,
                isbn13=args.isbn13 is not None,
            )
            name = f"isbn-{isbn}"
        if args.output is not None and args.output.exists():
            raise FileExistsError(f"Output already exists: {args.output}")
        url = cover_url(args.book_id, isbn)
        data = fetch(url)
        extension = image_extension(data)
        output = args.output or Path("assets") / (name + extension)
        if output.suffix.lower() not in {extension, ".jpeg" if extension == ".jpg" else extension}:
            raise ValueError(f"Output filename must end in {extension} for this image.")
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("xb") as f:
            f.write(data)
        print(f"Saved {output} ({len(data):,} bytes)\nSource: {url}")
    except (OSError, URLError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
