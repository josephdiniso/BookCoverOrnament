# BookCoverOrnament

## AI Disclosure

All code was written using AI, guided by me.

## What is this?

Every year, my wife makes a Christmas ornament with miniatures of the books she read that year:

<img src="./docs/images/Ornament.png" alt="Image of a clear Christmas ornament filled with miniature book covers" width="300">

If you read 5 books a year, manually formatting the book covers and printing them is easy. But if you're like my wife and you read 150+ books a year, you'll want to automate it.

This repo has the code you need to format the book covers onto 8.5" x 11" paper, like this:

![Image of book covers formatted onto 8.5" x 11" paper to print out and cut](./docs/images/example-ornaments.png)

(These are example books)

All you need as input is your Goodreads reading data.

## Setup

Filtering and downloading use Python's standard library and does not need any special installation.

Generating a PDF of the titles needs Pillow and ReportLab:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-pdf.txt
```

Create a folder, `assets/`.

```bash
mkdir -p assets
```

## Getting Your Goodreads Data

1. Log in to [goodreads.com](https://goodreads.com) on desktop.
2. Go to "My Books".
3. Go to "Tools" > "Import/Export" > "Export Library", download the .csv file to your `assets/` folder.

## Run the pipeline

Update the years and file names accordingly.

```bash
python filter_goodreads.py assets/original_export.csv 2026 -o assets/books_2026.csv
python download_covers.py assets/books_2026.csv --output-dir assets/Covers_2026 --report assets/covers_2026.csv
python create_ornaments_pdf.py assets/books_2026.csv --cover-dir assets/Covers_2026 -o assets/ornaments_2026.pdf
```

- **Filter:** Keeps all books read in the specified year as well as all books marked as `currently-reading`.
  - Check the output of *filter* and prune accordingly.
- **Covers:** Downloads the covers of books, first trying ISBN and then Goodreads ID.
- **PDF:** Generates a PDF with the book covers formatted. There are 6 books per page.

**Print on 11 x 8.5 inch paper at Actual Size / 100%, not Fit to Page.**
