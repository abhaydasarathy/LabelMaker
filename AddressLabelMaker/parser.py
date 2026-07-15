"""
parser.py
Address parsing from plain text, CSV, and Excel files.
Handles both comma-separated single-line and multi-line block formats.
"""

from __future__ import annotations
import csv
import io
import re
import os
from typing import Optional

import openpyxl
import pandas as pd


# ---------------------------------------------------------------------------
# Address dataclass
# ---------------------------------------------------------------------------
class Address:
    """Represents a single parsed address as a list of display lines."""

    def __init__(self, lines: list[str]) -> None:
        self.lines: list[str] = [l.strip() for l in lines if l.strip()]

    def is_valid(self) -> bool:
        return len(self.lines) > 0

    def render_lines(self) -> list[str]:
        return self.lines

    def __repr__(self) -> str:
        return f"Address({self.lines!r})"


# ---------------------------------------------------------------------------
# Core parsing functions
# ---------------------------------------------------------------------------

def parse_text(raw: str) -> list[Address]:
    """
    Parse raw text into a list of Address objects.

    Supports two formats:
      1. Comma-separated single line:
         "KVS Narayanan, Old 50, 2nd Floor, Nachiappa Street, Mylapore, Chennai, 600004"
      2. Multi-line block (blank line separates addresses):
         "KVS Narayanan
          Old 50
          ...
         "
    """
    if not raw or not raw.strip():
        return []

    # Detect format: if the majority of non-empty lines have commas,
    # treat each non-empty line as a comma-separated address.
    lines = raw.splitlines()
    non_empty = [l for l in lines if l.strip()]

    if not non_empty:
        return []

    comma_lines = sum(1 for l in non_empty if "," in l)
    comma_ratio = comma_lines / len(non_empty)

    if comma_ratio >= 0.6:
        # Format 1: each line is one address, comma-separated
        addresses = []
        for line in non_empty:
            parts = [p.strip() for p in line.split(",") if p.strip()]
            if parts:
                addresses.append(Address(_smart_wrap_parts(parts)))
        return addresses
    else:
        # Format 2: blank line separates addresses
        return _parse_block_format(raw)


def _parse_block_format(raw: str) -> list[Address]:
    """Parse block format where blank lines separate addresses."""
    addresses = []
    current_block: list[str] = []

    for line in raw.splitlines():
        stripped = line.strip()
        if stripped:
            # Check if this single line is itself comma-separated (mixed input)
            if "," in stripped and len(stripped.split(",")) >= 3:
                parts = [p.strip() for p in stripped.split(",") if p.strip()]
                current_block.extend(_smart_wrap_parts(parts))
            else:
                current_block.append(stripped)
        else:
            if current_block:
                addresses.append(Address(current_block))
                current_block = []

    if current_block:
        addresses.append(Address(current_block))

    return addresses


def _smart_wrap_parts(parts: list[str]) -> list[str]:
    """
    Given comma-split parts of an address, group them into logical lines:
    - Name → line 1
    - Street details (house no, floor, street name) → line 2 (joined)
    - Area/locality → line 3
    - City + Pincode → last line
    """
    if len(parts) <= 2:
        return parts

    # Heuristic grouping
    result: list[str] = []

    # Line 1: Name (usually first part, longer text without digits alone)
    result.append(parts[0])

    # Middle parts: group street-level info
    middle = parts[1:-2] if len(parts) > 3 else parts[1:-1]
    if middle:
        # Sub-group middle: up to 2 parts per line to keep readable
        for i in range(0, len(middle), 2):
            chunk = middle[i:i+2]
            result.append(", ".join(chunk))

    # Second-to-last: area/locality
    if len(parts) >= 3:
        result.append(parts[-2])

    # Last: city pincode (join last two if last looks like a pincode)
    last = parts[-1]
    if re.match(r"^\d{4,6}$", last) and len(parts) >= 2:
        # Merge city + pincode
        city_pin = f"{parts[-2]} {last}"
        if result and result[-1] == parts[-2]:
            result[-1] = city_pin
        else:
            result.append(city_pin)
    else:
        result.append(last)

    # Deduplicate consecutive identical lines
    deduped: list[str] = []
    for line in result:
        if not deduped or deduped[-1] != line:
            deduped.append(line)

    return deduped


# ---------------------------------------------------------------------------
# File import
# ---------------------------------------------------------------------------

def parse_txt_file(path: str) -> list[Address]:
    """Parse a plain text file."""
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return parse_text(f.read())


def parse_csv_file(path: str) -> list[Address]:
    """
    Parse a CSV file.
    Each row is treated as one address; columns are joined as address lines.
    """
    addresses: list[Address] = []
    with open(path, "r", encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.reader(f)
        rows = list(reader)

    if not rows:
        return []

    # Check if first row looks like a header
    first = rows[0]
    has_header = any(
        cell.lower() in {"name", "address", "city", "state", "zip", "pincode", "street"}
        for cell in first
    )

    data_rows = rows[1:] if has_header else rows

    for row in data_rows:
        parts = [cell.strip() for cell in row if cell.strip()]
        if parts:
            if len(parts) == 1 and "," in parts[0]:
                # Entire address in one cell
                sub = [p.strip() for p in parts[0].split(",") if p.strip()]
                addresses.append(Address(_smart_wrap_parts(sub)))
            else:
                addresses.append(Address(_smart_wrap_parts(parts)))

    return addresses


def parse_excel_file(path: str) -> list[Address]:
    """
    Parse an Excel file (.xlsx).
    Each row is one address; columns are address components.
    """
    addresses: list[Address] = []
    try:
        df = pd.read_excel(path, dtype=str, header=None)
        # Try detecting header row
        first_row = df.iloc[0].tolist() if len(df) > 0 else []
        has_header = any(
            str(cell).lower() in {"name", "address", "city", "state", "zip",
                                   "pincode", "street", "address1", "address2"}
            for cell in first_row
        )
        start = 1 if has_header else 0

        for _, row in df.iloc[start:].iterrows():
            parts = [str(v).strip() for v in row if str(v).strip() not in {"nan", "None", ""}]
            if parts:
                addresses.append(Address(_smart_wrap_parts(parts)))

    except Exception as e:
        # Fallback: try openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        ws = wb.active
        for row in ws.iter_rows(values_only=True):
            parts = [str(cell).strip() for cell in row
                     if cell is not None and str(cell).strip() not in {"None", ""}]
            if parts:
                addresses.append(Address(_smart_wrap_parts(parts)))
        wb.close()

    return addresses


def parse_file(path: str) -> list[Address]:
    """Auto-detect file type and parse."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".txt":
        return parse_txt_file(path)
    elif ext == ".csv":
        return parse_csv_file(path)
    elif ext in (".xlsx", ".xls", ".xlsm"):
        return parse_excel_file(path)
    else:
        # Try as plain text
        return parse_txt_file(path)


# ---------------------------------------------------------------------------
# Wrap address lines to fit label width (used by pdf_generator)
# ---------------------------------------------------------------------------

def wrap_address_to_lines(
    address: Address,
    max_width_pt: float,
    font_name: str,
    font_size: int,
) -> list[str]:
    """
    Word-wrap each address line to fit within max_width_pt.
    Uses a character-based approximation (ReportLab stringWidth not imported here).
    """
    from reportlab.pdfbase.pdfmetrics import stringWidth  # lazy import

    result: list[str] = []
    for line in address.lines:
        words = line.split()
        if not words:
            continue
        current = ""
        for word in words:
            test = f"{current} {word}".strip() if current else word
            w = stringWidth(test, font_name, font_size)
            if w <= max_width_pt:
                current = test
            else:
                if current:
                    result.append(current)
                current = word
        if current:
            result.append(current)
    return result
