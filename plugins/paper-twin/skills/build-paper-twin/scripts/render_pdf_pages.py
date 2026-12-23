# /// script
# requires-python = ">=3.10"
# dependencies = ["pypdfium2>=4.0", "pillow>=10.0"]
# ///
"""Render PDF pages to PNG images for local visual inspection.

Renders all or selected 1-based pages of a source PDF at a chosen scale factor
into ``page-001.png``, ``page-002.png``, ... inside an output directory using
atomic writes::

    uv run --script SCRIPT --pdf PAPER.pdf --out-dir paper/pages --scale 2.0

Prints compact JSON summarizing the source PDF, output directory, page count,
rendered page numbers and written PNG paths (and optionally saves it to
``--out``). Exit status: 0 on success, 2 on invalid or unreadable input.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pypdfium2 as pdfium


def parse_page_range(spec: str | None, page_count: int) -> list[int]:
    """Parse an optional 1-based page specification like ``'1-5,8'`` into sorted page numbers."""

    if spec is None or not spec.strip():
        return list(range(1, page_count + 1))

    pages: set[int] = set()
    for raw_part in spec.split(","):
        part = raw_part.strip()
        if not part:
            raise ValueError(f"empty page range entry in {spec!r}")
        if "-" in part:
            bounds = [item.strip() for item in part.split("-")]
            if len(bounds) != 2 or not bounds[0] or not bounds[1]:
                raise ValueError(f"invalid page range {part!r}")
            start = int(bounds[0])
            end = int(bounds[1])
            if start < 1 or end > page_count or start > end:
                raise ValueError(f"page range {part!r} is outside valid bounds 1..{page_count}")
            pages.update(range(start, end + 1))
        else:
            page_num = int(part)
            if page_num < 1 or page_num > page_count:
                raise ValueError(f"page {page_num} is outside valid bounds 1..{page_count}")
            pages.add(page_num)
    return sorted(pages)


def _write_png_atomic(image: Any, out_path: Path) -> None:
    """Save a PIL image to ``out_path`` via a same-directory temporary file."""

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=out_path.parent,
            prefix=f".{out_path.stem}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            image.save(handle, format="PNG")
        os.replace(tmp_path, out_path)
    except Exception:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def _write_text_atomic(text: str, out_path: Path) -> None:
    """Write UTF-8 text to ``out_path`` via a same-directory temporary file."""

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=out_path.parent,
            prefix=f".{out_path.stem}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            handle.write(text)
        os.replace(tmp_path, out_path)
    except Exception:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def render_pages(
    pdf_path: Path,
    out_dir: Path,
    *,
    scale: float = 2.0,
    pages_spec: str | None = None,
) -> dict[str, Any]:
    """Render requested pages of ``pdf_path`` to PNG files inside ``out_dir``."""

    if not math.isfinite(scale) or scale <= 0:
        raise ValueError(f"scale must be a positive finite number, got {scale!r}")

    doc = pdfium.PdfDocument(str(pdf_path))
    try:
        page_count = len(doc)
        rendered_pages = parse_page_range(pages_spec, page_count)
        out_dir.mkdir(parents=True, exist_ok=True)
        files: list[str] = []
        for page_num in rendered_pages:
            page = doc[page_num - 1]
            try:
                bitmap = page.render(scale=scale)
                try:
                    image = bitmap.to_pil()
                    try:
                        target = out_dir / f"page-{page_num:03d}.png"
                        _write_png_atomic(image, target)
                        files.append(str(target))
                    finally:
                        image.close()
                finally:
                    bitmap.close()
            finally:
                page.close()
    finally:
        doc.close()

    return {
        "pdf": str(pdf_path),
        "out_dir": str(out_dir),
        "page_count": page_count,
        "rendered_pages": rendered_pages,
        "files": files,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Parse CLI arguments, render PDF pages and emit a compact JSON summary."""

    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--pdf", type=Path, required=True, help="source paper PDF")
    parser.add_argument("--out-dir", type=Path, required=True, help="output directory for PNGs")
    parser.add_argument(
        "--scale",
        type=float,
        default=2.0,
        help="render scale factor (default: 2.0)",
    )
    parser.add_argument(
        "--pages",
        type=str,
        default=None,
        help="optional 1-based page range, e.g. 1-5,8",
    )
    parser.add_argument("--out", type=Path, help="optional JSON report path")
    args = parser.parse_args(argv)
    try:
        if not args.pdf.is_file():
            raise FileNotFoundError(f"PDF not found: {args.pdf}")
        summary = render_pages(
            args.pdf,
            args.out_dir,
            scale=args.scale,
            pages_spec=args.pages,
        )
    except (OSError, ValueError, TypeError, pdfium.PdfiumError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    text = json.dumps(summary, ensure_ascii=False)
    if args.out:
        _write_text_atomic(text + "\n", args.out)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
