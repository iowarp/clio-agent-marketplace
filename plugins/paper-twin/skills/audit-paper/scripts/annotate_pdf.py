# /// script
# requires-python = ">=3.10"
# dependencies = ["pypdf>=4.0", "pyarrow>=14.0"]
# ///
"""Place PDF highlight annotations for audit findings at their locations in a paper.

Reads findings from a ``.parquet`` or ``.json`` file, locates each finding's page
and text span in the source PDF, attaches a ``/Highlight`` annotation carrying
the finding's neutral description, and writes the annotated copy atomically::

    uv run --no-project SCRIPT --pdf PAPER.pdf --findings findings.parquet \
        --out annotated.pdf --report REPORT.json

Each finding row may include ``location``, ``page`` (1-based), ``anchor_text``,
``pass``, ``tested``, ``result`` and ``class``. Exit status: 0 when the annotated
PDF is written, 2 when the inputs cannot be read or used.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pypdf import PdfReader, PdfWriter
from pypdf.generic import (
    ArrayObject,
    DictionaryObject,
    FloatObject,
    NameObject,
    NumberObject,
    TextStringObject,
)

_PAGE_PATTERN = re.compile(r"\b(?:page|p\.)\s*(\d+)\b", re.IGNORECASE)
_ANCHOR_PATTERNS = (
    re.compile(r"\bFig(?:ure)?\.?\s*\d+[A-Za-z]?\b", re.IGNORECASE),
    re.compile(r"\bTable\s*\d+[A-Za-z]?\b", re.IGNORECASE),
    re.compile(r"\bEq(?:uation)?\.?\s*\(?\d+\)?", re.IGNORECASE),
    re.compile(r"\bSection\s*\d+(?:\.\d+)*\b", re.IGNORECASE),
)
_HIGHLIGHT_COLOR = (1.0, 0.88, 0.35)


@dataclass
class _LineSpan:
    """One extracted line of text with its approximate user-space bounds."""

    text: str
    norm: str
    x1: float
    y1: float
    x2: float
    y2: float


@dataclass
class _PageIndex:
    """Extracted text geometry for one PDF page."""

    width: float
    height: float
    left: float
    bottom: float
    right: float
    top: float
    full_norm: str
    lines: list[_LineSpan]


def _normalize(text: object) -> str:
    return " ".join(str(text or "").split()).casefold()


def _clean_value(value: object) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def _clean_text(value: object) -> str:
    cleaned = _clean_value(value)
    return "" if cleaned is None else str(cleaned).strip()


def load_findings(path: Path) -> list[dict[str, Any]]:
    """Load finding rows from a JSON or Parquet file."""

    suffix = path.suffix.lower()
    if suffix == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, Mapping):
            rows = payload.get("findings")
            if not isinstance(rows, list):
                raise ValueError(f"{path} JSON object must hold a 'findings' list")
        elif isinstance(payload, list):
            rows = payload
        else:
            raise ValueError(f"{path} must hold a list of findings or an object with 'findings'")
    elif suffix == ".parquet":
        try:
            import pyarrow.parquet as pq

            rows = pq.read_table(path).to_pylist()
        except ImportError:
            try:
                import pandas as pd
            except ImportError as exc:
                raise ValueError("pyarrow or pandas is required to read .parquet findings") from exc
            rows = pd.read_parquet(path).to_dict(orient="records")
    else:
        raise ValueError(f"unsupported findings format {suffix!r}; expected .json or .parquet")

    normalized: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, Mapping):
            raise ValueError("every finding entry must be an object")
        normalized.append({str(k): _clean_value(v) for k, v in row.items()})
    return normalized


def _index_page(page: Any) -> _PageIndex:
    box = page.mediabox
    left, bottom = float(box.left), float(box.bottom)
    right, top = float(box.right), float(box.top)
    width = max(right - left, 1.0)
    height = max(top - bottom, 1.0)
    raw_spans: list[tuple[str, float, float, float]] = []

    def visitor(text: str, cm: Any, tm: Any, _font_dict: Any, font_size: float) -> None:
        chunk = " ".join(text.split())
        if not chunk:
            return
        try:
            tx = float(tm[4]) if tm and len(tm) >= 6 else left + 36.0
            ty = float(tm[5]) if tm and len(tm) >= 6 else top - 72.0
            if cm and len(cm) >= 6:
                x = float(cm[0]) * tx + float(cm[2]) * ty + float(cm[4])
                y = float(cm[1]) * tx + float(cm[3]) * ty + float(cm[5])
            else:
                x, y = tx, ty
        except (TypeError, ValueError, IndexError):
            x, y = left + 36.0, top - 72.0
        size = max(min(abs(float(font_size or 10.0)), 36.0), 8.0)
        raw_spans.append((chunk, x, y, size))

    try:
        full_text = page.extract_text(visitor_text=visitor) or ""
    except Exception:
        full_text = page.extract_text() or ""

    lines: list[_LineSpan] = []
    margin = min(36.0, width * 0.08)
    for chunk, x, y, size in raw_spans:
        x1 = max(left + 4.0, min(x, right - 24.0))
        est_width = max(len(chunk) * size * 0.48, 28.0)
        x2 = min(right - margin * 0.5, max(x1 + 24.0, x1 + est_width))
        y1 = max(bottom + 4.0, min(y - size * 0.25, top - 16.0))
        y2 = min(top - 4.0, max(y1 + 10.0, y + size * 0.95))
        merged = False
        for line in reversed(lines[-6:]):
            if abs(line.y1 - y1) <= max(6.0, 0.7 * size):
                line.text = f"{line.text} {chunk}".strip()
                line.norm = _normalize(line.text)
                line.x1 = min(line.x1, x1)
                line.x2 = max(line.x2, x2)
                line.y1 = min(line.y1, y1)
                line.y2 = max(line.y2, y2)
                merged = True
                break
        if not merged:
            lines.append(_LineSpan(chunk, _normalize(chunk), x1, y1, x2, y2))

    return _PageIndex(
        width=width,
        height=height,
        left=left,
        bottom=bottom,
        right=right,
        top=top,
        full_norm=_normalize(full_text),
        lines=lines,
    )


def _location_queries(location: str, anchor_text: str) -> list[str]:
    queries: list[str] = []
    if anchor_text:
        queries.append(anchor_text)
    if location:
        for pattern in _ANCHOR_PATTERNS:
            for match in pattern.findall(location):
                if match not in queries:
                    queries.append(match)
        if location not in queries:
            queries.append(location)
    return queries


def _match_printed_page(
    page_num: int, pages: Sequence[_PageIndex], queries: Sequence[str]
) -> int | None:
    token_re = re.compile(rf"\b{re.escape(str(page_num))}\b")
    candidates = [idx for idx, page in enumerate(pages) if token_re.search(page.full_norm)]
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        first_hit: int | None = None
        for query in queries:
            needle = _normalize(query)
            if len(needle) < 3:
                continue
            hits = [idx for idx in candidates if needle in pages[idx].full_norm]
            if len(hits) == 1:
                return hits[0]
            if hits and first_hit is None:
                first_hit = hits[0]
        if first_hit is not None:
            return first_hit
    return None


def _resolve_page(
    finding: Mapping[str, Any], pages: Sequence[_PageIndex], queries: Sequence[str]
) -> int:
    num_pages = len(pages)
    if num_pages == 0:
        return 0
    explicit_page_num: int | None = None
    explicit = finding.get("page")
    if explicit is not None and not isinstance(explicit, bool):
        try:
            page_num = int(explicit)
            if 1 <= page_num <= num_pages:
                return page_num - 1
            if page_num > num_pages:
                explicit_page_num = page_num
                matched_idx = _match_printed_page(page_num, pages, queries)
                if matched_idx is not None:
                    return matched_idx
        except (TypeError, ValueError):
            pass

    location = _clean_text(finding.get("location"))
    match = _PAGE_PATTERN.search(location)
    if match:
        page_num = int(match.group(1))
        if 1 <= page_num <= num_pages:
            return page_num - 1
        if page_num > num_pages and page_num != explicit_page_num:
            matched_idx = _match_printed_page(page_num, pages, queries)
            if matched_idx is not None:
                return matched_idx

    for query in queries:
        needle = _normalize(query)
        if len(needle) < 3:
            continue
        for idx, page in enumerate(pages):
            if needle in page.full_norm:
                return idx
    return 0


def _locate_rect(
    page: _PageIndex, queries: Sequence[str], fallback_slot: int
) -> tuple[tuple[float, float, float, float], bool]:
    for query in queries:
        needle = _normalize(query)
        if len(needle) < 3:
            continue
        for line in page.lines:
            if needle in line.norm:
                return (line.x1, line.y1, line.x2, line.y2), True

    tokens = [
        tok
        for query in queries
        for tok in re.findall(r"[a-z0-9]+", _normalize(query))
        if len(tok) >= 3
    ]
    if len(tokens) >= 2:
        best_line: _LineSpan | None = None
        best_score = 1
        for line in page.lines:
            score = sum(1 for tok in set(tokens) if tok in line.norm)
            if score > best_score:
                best_score = score
                best_line = line
        if best_line is not None:
            return (best_line.x1, best_line.y1, best_line.x2, best_line.y2), True

    margin_x = min(36.0, page.width * 0.08)
    band_height = 14.0
    step = 18.0
    y2 = max(page.bottom + band_height + 8.0, page.top - 36.0 - fallback_slot * step)
    y1 = max(page.bottom + 8.0, y2 - band_height)
    x1 = page.left + margin_x
    x2 = max(x1 + 72.0, page.right - margin_x)
    return (x1, y1, x2, y2), False


def _format_contents(finding: Mapping[str, Any]) -> str:
    finding_class = _clean_text(finding.get("class"))
    pass_name = _clean_text(finding.get("pass"))
    location = _clean_text(finding.get("location"))
    tested = _clean_text(finding.get("tested"))
    result = _clean_text(finding.get("result"))

    header_parts = [part for part in (finding_class, pass_name) if part]
    prefix = f"[{' | '.join(header_parts)}] " if header_parts else ""
    details: list[str] = []
    if tested:
        details.append(f"tested: {tested}")
    if result:
        details.append(f"result: {result}")
    body = "; ".join(details)
    if location and body:
        return f"{prefix}{location} — {body}"
    return f"{prefix}{location or body or 'audit finding'}"


def _highlight_annotation(
    rect: tuple[float, float, float, float], contents: str
) -> DictionaryObject:
    x1, y1, x2, y2 = rect
    return DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Annot"),
            NameObject("/Subtype"): NameObject("/Highlight"),
            NameObject("/Rect"): ArrayObject(
                [FloatObject(x1), FloatObject(y1), FloatObject(x2), FloatObject(y2)]
            ),
            NameObject("/QuadPoints"): ArrayObject(
                [
                    FloatObject(x1),
                    FloatObject(y2),
                    FloatObject(x2),
                    FloatObject(y2),
                    FloatObject(x1),
                    FloatObject(y1),
                    FloatObject(x2),
                    FloatObject(y1),
                ]
            ),
            NameObject("/Contents"): TextStringObject(contents),
            NameObject("/T"): TextStringObject("paper-twin"),
            NameObject("/C"): ArrayObject([FloatObject(c) for c in _HIGHLIGHT_COLOR]),
            NameObject("/F"): NumberObject(4),
        }
    )


def _write_pdf_atomic(writer: PdfWriter, out_path: Path) -> None:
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
            writer.write(handle)
        os.replace(tmp_path, out_path)
    except Exception:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def annotate(
    pdf_path: Path, findings: Sequence[Mapping[str, Any]], out_path: Path
) -> dict[str, Any]:
    """Attach highlight annotations for ``findings`` onto ``pdf_path`` and write ``out_path``."""

    reader = PdfReader(str(pdf_path))
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)

    page_indexes = [_index_page(page) for page in reader.pages]
    fallback_counts: dict[int, int] = {}
    records: list[dict[str, Any]] = []

    if page_indexes:
        for index, finding in enumerate(findings):
            location = _clean_text(finding.get("location"))
            anchor_text = _clean_text(finding.get("anchor_text"))
            queries = _location_queries(location, anchor_text)
            page_idx = _resolve_page(finding, page_indexes, queries)
            slot = fallback_counts.get(page_idx, 0)
            rect, matched = _locate_rect(page_indexes[page_idx], queries, slot)
            if not matched:
                fallback_counts[page_idx] = slot + 1
            contents = _format_contents(finding)
            writer.add_annotation(
                page_number=page_idx,
                annotation=_highlight_annotation(rect, contents),
            )
            records.append(
                {
                    "index": index,
                    "page": page_idx + 1,
                    "location": location,
                    "class": _clean_text(finding.get("class")),
                    "pass": _clean_text(finding.get("pass")),
                    "rect": [round(coord, 2) for coord in rect],
                    "matched_text": matched,
                }
            )

    _write_pdf_atomic(writer, out_path)
    pages_annotated = sorted({row["page"] for row in records})
    return {
        "pdf": str(pdf_path),
        "out": str(out_path),
        "findings_count": len(findings),
        "annotated_count": len(records),
        "pages_annotated": pages_annotated,
        "annotations": records,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--pdf", type=Path, required=True, help="source paper PDF")
    parser.add_argument("--findings", type=Path, required=True, help="findings .parquet or .json")
    parser.add_argument("--out", type=Path, required=True, help="output annotated PDF")
    parser.add_argument("--report", type=Path, help="optional JSON report path")
    args = parser.parse_args(argv)
    try:
        if not args.pdf.is_file():
            raise FileNotFoundError(f"PDF not found: {args.pdf}")
        if not args.findings.is_file():
            raise FileNotFoundError(f"findings file not found: {args.findings}")
        findings = load_findings(args.findings)
        summary = annotate(args.pdf, findings, args.out)
    except (OSError, ValueError, TypeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    text = json.dumps(summary, indent=2, ensure_ascii=False)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
