"""
pdf_generator.py
Generates address label PDFs using ReportLab with vector text,
rounded rectangles, configurable layout, and automatic pagination.
"""

from __future__ import annotations
import os
from typing import Optional

from reportlab.lib.colors import HexColor, white, black
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.lib.utils import ImageReader

from settings import LabelSettings, PAPER_SIZES
from parser import Address, wrap_address_to_lines


# ReportLab built-in fonts that support bold/italic variants
_SAFE_FONTS = {
    "Helvetica": {
        "regular": "Helvetica",
        "bold": "Helvetica-Bold",
        "italic": "Helvetica-Oblique",
        "bolditalic": "Helvetica-BoldOblique",
    },
    "Times-Roman": {
        "regular": "Times-Roman",
        "bold": "Times-Bold",
        "italic": "Times-Italic",
        "bolditalic": "Times-BoldItalic",
    },
    "Courier": {
        "regular": "Courier",
        "bold": "Courier-Bold",
        "italic": "Courier-Oblique",
        "bolditalic": "Courier-BoldOblique",
    },
}


def _resolve_font(settings: LabelSettings) -> str:
    """Resolve the best ReportLab font name from settings."""
    base = settings.font_name
    variants = _SAFE_FONTS.get(base, _SAFE_FONTS["Helvetica"])
    if settings.font_bold and settings.font_italic:
        return variants["bolditalic"]
    elif settings.font_bold:
        return variants["bold"]
    elif settings.font_italic:
        return variants["italic"]
    return variants["regular"]


def _hex_to_color(hex_str: str):
    """Convert hex color string to ReportLab Color."""
    try:
        return HexColor(hex_str)
    except Exception:
        return black


def _draw_label(
    c: canvas.Canvas,
    x: float,
    y: float,
    width: float,
    height: float,
    lines: list[str],
    settings: LabelSettings,
    font_name: str,
) -> None:
    """Draw a single label at (x, y) in ReportLab coordinate space."""
    radius = settings.border_radius_pt()
    border_w = settings.border_width
    padding = settings.padding_pt()
    font_size = settings.font_size
    line_height = font_size * 1.3

    bg_color = _hex_to_color(settings.label_color)
    border_color = _hex_to_color(settings.border_color)
    text_color = _hex_to_color(settings.text_color)

    # Draw rounded rectangle background
    c.saveState()
    c.setFillColor(bg_color)
    c.setStrokeColor(border_color)
    c.setLineWidth(border_w)
    c.roundRect(x, y, width, height, radius, fill=1, stroke=1)
    c.restoreState()

    # Clip text to label bounds
    c.saveState()
    p = c.beginPath()
    p.roundRect(x + border_w, y + border_w,
                width - 2 * border_w, height - 2 * border_w, radius)
    c.clipPath(p, stroke=0, fill=0)

    # Calculate total text block height
    total_text_h = len(lines) * line_height
    usable_h = height - 2 * padding
    usable_w = width - 2 * padding

    # Vertically centre text block
    start_y = y + height - padding - font_size
    if total_text_h < usable_h:
        start_y = y + (height + total_text_h) / 2 - font_size

    c.setFont(font_name, font_size)
    c.setFillColor(text_color)

    text_x = x + padding
    cur_y = start_y

    for line in lines:
        if cur_y < y + padding - line_height:
            break  # clip overflow
        c.drawString(text_x, cur_y, line)
        cur_y -= line_height

    c.restoreState()


def generate_pdf(
    addresses: list[Address],
    settings: LabelSettings,
    output_path: str,
    progress_callback=None,
) -> int:
    """
    Generate a PDF of address labels.

    Returns the number of pages generated.
    """
    if not addresses:
        raise ValueError("No addresses to generate labels for.")

    page_w, page_h = settings.paper_size_pt()
    label_w = settings.label_width_pt()
    label_h = settings.label_height_pt()
    top_m = settings.top_margin_pt()
    left_m = settings.left_margin_pt()
    h_gap = settings.horizontal_gap_pt()
    v_gap = settings.vertical_gap_pt()
    rows = settings.rows
    cols = settings.columns
    padding = settings.padding_pt()
    font_name = _resolve_font(settings)
    font_size = settings.font_size
    labels_per_page = rows * cols

    c = canvas.Canvas(output_path, pagesize=(page_w, page_h))
    c.setTitle("Address Labels")
    c.setAuthor("Address Label Maker")

    total = len(addresses)
    pages = 0
    idx = 0

    while idx < total:
        pages += 1
        # Page batch
        page_labels = addresses[idx: idx + labels_per_page]

        for label_idx, address in enumerate(page_labels):
            row = label_idx // cols
            col = label_idx % cols

            # Top-left corner of label in ReportLab space (origin bottom-left)
            lx = left_m + col * (label_w + h_gap)
            ly = page_h - top_m - (row + 1) * label_h - row * v_gap

            # Wrap text to fit label
            usable_w = label_w - 2 * padding
            wrapped = wrap_address_to_lines(address, usable_w, font_name, font_size)

            _draw_label(c, lx, ly, label_w, label_h, wrapped, settings, font_name)

            if progress_callback:
                progress_callback(idx + label_idx + 1, total)

        idx += labels_per_page

        if idx < total:
            c.showPage()

    c.save()
    return pages


def generate_preview_pdf(
    addresses: list[Address],
    settings: LabelSettings,
    output_path: str,
    max_pages: int = 3,
) -> int:
    """
    Like generate_pdf but caps pages for fast preview rendering.
    """
    labels_per_page = settings.labels_per_page()
    preview_addresses = addresses[: max_pages * labels_per_page]
    return generate_pdf(preview_addresses, settings, output_path)
