#!/usr/bin/env python3
"""Compress macOS screenshots from ~/Downloads into this project's folders."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path

try:
    from PIL import Image
except ImportError:  # pragma: no cover - handled by main
    Image = None

PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_DOWNLOADS = Path.home() / "Downloads"


@dataclass(frozen=True)
class Candidate:
    path: Path
    format_name: str


@dataclass(frozen=True)
class CompressionResult:
    candidate: Candidate
    original_size: int

    @property
    def compression_ratio(self) -> float:
        return 1 - self.candidate.path.stat().st_size / self.original_size



def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compress ~/Downloads/스크린샷*.png using WebP and pngquant."
    )
    parser.add_argument(
        "files",
        nargs="*",
        type=Path,
        help="PNG files to process (defaults to ~/Downloads/스크린샷*.png).",
    )
    parser.add_argument(
        "--downloads-dir",
        type=Path,
        default=DEFAULT_DOWNLOADS,
        help="Directory to search for screenshots (default: ~/Downloads).",
    )
    parser.add_argument(
        "--webp-quality",
        type=int,
        default=82,
        choices=range(0, 101),
        metavar="0-100",
        help="WebP quality (default: 82).",
    )
    parser.add_argument(
        "--pngquant-quality",
        default="65-90",
        help="pngquant quality range (default: 65-90).",
    )
    parser.add_argument(
        "--keep-both",
        action="store_true",
        help="Keep both compressed candidates instead of only the smaller file.",
    )
    return parser.parse_args()


def default_files(downloads_dir: Path) -> list[Path]:
    """Find screenshots regardless of macOS's NFC/NFD Korean filename form."""
    return sorted(
        (
            path
            for path in downloads_dir.iterdir()
            if path.is_file()
            and unicodedata.normalize("NFC", path.name).startswith("스크린샷")
            and path.suffix.casefold() == ".png"
        ),
        key=lambda path: unicodedata.normalize("NFC", path.name),
    )


def unique_destination(directory: Path, filename: str) -> Path:
    destination = directory / filename
    if not destination.exists():
        return destination

    stem, suffix = Path(filename).stem, Path(filename).suffix
    index = 2
    while True:
        destination = directory / f"{stem} ({index}){suffix}"
        if not destination.exists():
            return destination
        index += 1


def make_webp(source: Path, output: Path, quality: int) -> None:
    assert Image is not None
    with Image.open(source) as image:
        image.save(output, "WEBP", quality=quality, method=6)


def make_pngquant(source: Path, output: Path, quality: str) -> None:
    subprocess.run(
        ["pngquant", "--force", "--output", str(output), "--quality", quality, "--", str(source)],
        check=True,
        capture_output=True,
        text=True,
    )


def process(source: Path, compressed_dir: Path, original_dir: Path, args: argparse.Namespace) -> CompressionResult:
    if not source.is_file():
        raise FileNotFoundError(f"Not a file: {source}")
    if source.suffix.lower() != ".png":
        raise ValueError(f"Only PNG files are supported: {source}")

    original_size = source.stat().st_size
    with tempfile.TemporaryDirectory(prefix="compress-screenshot-") as temp_dir_name:
        temp_dir = Path(temp_dir_name)
        webp = temp_dir / f"{source.stem}.webp"
        quantized = temp_dir / f"{source.stem}.png"
        make_webp(source, webp, args.webp_quality)
        make_pngquant(source, quantized, args.pngquant_quality)

        candidates = [Candidate(webp, "WebP"), Candidate(quantized, "pngquant")]
        winner = min(candidates, key=lambda candidate: candidate.path.stat().st_size)

        if args.keep_both:
            winner_destination: Path | None = None
            for candidate in candidates:
                destination = unique_destination(compressed_dir, candidate.path.name)
                shutil.move(str(candidate.path), destination)
                if candidate == winner:
                    winner_destination = destination
            assert winner_destination is not None
        else:
            winner_destination = unique_destination(compressed_dir, winner.path.name)
            shutil.move(str(winner.path), winner_destination)

        # Move the source only after both encoders succeeded and the winner was saved.
        original_destination = unique_destination(original_dir, source.name)
        shutil.move(str(source), original_destination)

    return CompressionResult(Candidate(winner_destination, winner.format_name), original_size)


def main() -> int:
    args = parse_args()
    if Image is None:
        print("Pillow is required. Install it with: python3 -m pip install Pillow", file=sys.stderr)
        return 2
    if shutil.which("pngquant") is None:
        print("pngquant is required. Install it with: brew install pngquant", file=sys.stderr)
        return 2

    compressed_dir = PROJECT_DIR / "compressed"
    original_dir = PROJECT_DIR / "original"
    compressed_dir.mkdir(parents=True, exist_ok=True)
    original_dir.mkdir(parents=True, exist_ok=True)

    sources = args.files or default_files(args.downloads_dir.expanduser())
    if not sources:
        print("No matching screenshots found.")
        return 0

    failures = 0
    for source in sources:
        source = source.expanduser()
        try:
            result = process(source, compressed_dir, original_dir, args)
            compressed_size = result.candidate.path.stat().st_size
            print(
                f"{source.name} -> {result.candidate.format_name}: "
                f"({result.compression_ratio:.1%} smaller, {compressed_size:,} bytes)"
            )
        except (OSError, subprocess.CalledProcessError, ValueError) as error:
            failures += 1
            detail = error.stderr.strip() if isinstance(error, subprocess.CalledProcessError) and error.stderr else str(error)
            print(f"Failed: {source}: {detail}", file=sys.stderr)

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
