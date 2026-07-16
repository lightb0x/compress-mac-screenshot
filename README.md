# compress-screenshots

A small Python CLI that processes Korean-named macOS screenshots from:

```text
~/Downloads/스크린샷*.png
```

For every source PNG it creates a WebP and a pngquant candidate, automatically keeps the smaller candidate in `compressed/`, and moves the original PNG into `original/`. A source is moved only after both conversions have succeeded, so failed files remain in Downloads for retrying.

## Setup

```sh
brew install pngquant
python3 -m pip install Pillow
```

## Use

From this directory:

```sh
python3 compress_screenshots.py
```

The program prints the selected format and output size for each screenshot. It exits successfully when no matching screenshots are found.

### Options

```sh
# Process specific PNGs instead of the default Downloads glob.
python3 compress_screenshots.py /path/to/image.png

# Use a different Downloads-like directory.
python3 compress_screenshots.py --downloads-dir /path/to/folder

# Retain both candidates in compressed/ (the default retains just the smaller one).
python3 compress_screenshots.py --keep-both

# Tune codecs.
python3 compress_screenshots.py --webp-quality 85 --pngquant-quality 70-90
```

Destination collisions are preserved by appending ` (2)`, ` (3)`, and so on; existing files are never overwritten.
