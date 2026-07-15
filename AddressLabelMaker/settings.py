"""
settings.py
Global application settings, defaults, and constants.
"""

from __future__ import annotations
import json
import os
from dataclasses import dataclass, field, asdict
from typing import Optional


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PRESETS_DIR = os.path.join(BASE_DIR, "presets")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")


# ---------------------------------------------------------------------------
# Paper sizes (in points: 1 pt = 1/72 inch)
# ---------------------------------------------------------------------------
PAPER_SIZES: dict[str, tuple[float, float]] = {
    "A4":     (595.276, 841.890),
    "Letter": (612.0,   792.0),
    "Legal":  (612.0,   1008.0),
}

UNIT_TO_POINTS: dict[str, float] = {
    "mm":   2.83465,
    "inch": 72.0,
    "pt":   1.0,
}


# ---------------------------------------------------------------------------
# Font defaults
# ---------------------------------------------------------------------------
DEFAULT_FONTS = [
    "Helvetica", "Helvetica-Bold", "Helvetica-Oblique",
    "Times-Roman", "Times-Bold", "Times-Italic",
    "Courier", "Courier-Bold", "Courier-Oblique",
]

FONT_SIZES = [8, 9, 10, 11, 12, 14, 16]

ZOOM_LEVELS = [50, 75, 100, 125, 150, 200]


# ---------------------------------------------------------------------------
# Label settings dataclass
# ---------------------------------------------------------------------------
@dataclass
class LabelSettings:
    """All configurable label and page settings."""

    # Template
    template_name: str = "Avery 5160"
    paper_size: str = "Letter"

    # Dimensions in mm
    label_width_mm: float = 66.675
    label_height_mm: float = 25.4
    rows: int = 10
    columns: int = 3
    top_margin_mm: float = 12.7
    bottom_margin_mm: float = 12.7
    left_margin_mm: float = 4.762
    right_margin_mm: float = 4.762
    horizontal_gap_mm: float = 3.175
    vertical_gap_mm: float = 0.0

    # Font
    font_name: str = "Helvetica"
    font_bold: bool = False
    font_italic: bool = False
    font_size: int = 10

    # Label appearance
    border_radius_mm: float = 2.0
    border_width: float = 0.5
    padding_mm: float = 3.0
    border_color: str = "#CCCCCC"
    background_color: str = "#FFFFFF"
    label_color: str = "#FFFFFF"
    text_color: str = "#000000"
    preview_bg: str = "#E0E0E0"

    # App appearance
    theme: str = "Dark"
    zoom: int = 100

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "LabelSettings":
        valid = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**valid)

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def load(cls, path: str) -> "LabelSettings":
        with open(path, "r", encoding="utf-8") as f:
            return cls.from_dict(json.load(f))

    # Convenience: resolved font name for ReportLab
    def resolved_font(self) -> str:
        base = self.font_name
        if self.font_bold and self.font_italic:
            return f"{base}-BoldOblique"
        elif self.font_bold:
            return f"{base}-Bold"
        elif self.font_italic:
            return f"{base}-Oblique"
        return base

    # Points helpers
    def label_width_pt(self) -> float:
        return self.label_width_mm * UNIT_TO_POINTS["mm"]

    def label_height_pt(self) -> float:
        return self.label_height_mm * UNIT_TO_POINTS["mm"]

    def top_margin_pt(self) -> float:
        return self.top_margin_mm * UNIT_TO_POINTS["mm"]

    def bottom_margin_pt(self) -> float:
        return self.bottom_margin_mm * UNIT_TO_POINTS["mm"]

    def left_margin_pt(self) -> float:
        return self.left_margin_mm * UNIT_TO_POINTS["mm"]

    def right_margin_pt(self) -> float:
        return self.right_margin_mm * UNIT_TO_POINTS["mm"]

    def horizontal_gap_pt(self) -> float:
        return self.horizontal_gap_mm * UNIT_TO_POINTS["mm"]

    def vertical_gap_pt(self) -> float:
        return self.vertical_gap_mm * UNIT_TO_POINTS["mm"]

    def padding_pt(self) -> float:
        return self.padding_mm * UNIT_TO_POINTS["mm"]

    def border_radius_pt(self) -> float:
        return self.border_radius_mm * UNIT_TO_POINTS["mm"]

    def paper_size_pt(self) -> tuple[float, float]:
        return PAPER_SIZES.get(self.paper_size, PAPER_SIZES["A4"])

    def labels_per_page(self) -> int:
        return self.rows * self.columns
