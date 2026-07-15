"""
templates.py
Built-in label templates and JSON preset loading/saving.
"""

from __future__ import annotations
import json
import os
from typing import Optional

from settings import LabelSettings, PRESETS_DIR


# ---------------------------------------------------------------------------
# Built-in templates (all dimensions in mm unless noted)
# ---------------------------------------------------------------------------
BUILTIN_TEMPLATES: dict[str, dict] = {
    "Avery 5160": {
        "paper_size": "Letter",
        "label_width_mm": 66.675,
        "label_height_mm": 25.4,
        "rows": 10,
        "columns": 3,
        "top_margin_mm": 12.7,
        "bottom_margin_mm": 12.7,
        "left_margin_mm": 4.762,
        "right_margin_mm": 4.762,
        "horizontal_gap_mm": 3.175,
        "vertical_gap_mm": 0.0,
    },
    "Avery L7160": {
        "paper_size": "A4",
        "label_width_mm": 63.5,
        "label_height_mm": 38.1,
        "rows": 7,
        "columns": 3,
        "top_margin_mm": 15.0,
        "bottom_margin_mm": 15.0,
        "left_margin_mm": 7.2,
        "right_margin_mm": 7.2,
        "horizontal_gap_mm": 2.5,
        "vertical_gap_mm": 0.0,
    },
    "30 Labels": {
        "paper_size": "Letter",
        "label_width_mm": 66.675,
        "label_height_mm": 25.4,
        "rows": 10,
        "columns": 3,
        "top_margin_mm": 12.7,
        "bottom_margin_mm": 12.7,
        "left_margin_mm": 4.762,
        "right_margin_mm": 4.762,
        "horizontal_gap_mm": 3.175,
        "vertical_gap_mm": 0.0,
    },
    "24 Labels": {
        "paper_size": "A4",
        "label_width_mm": 63.5,
        "label_height_mm": 33.9,
        "rows": 8,
        "columns": 3,
        "top_margin_mm": 13.0,
        "bottom_margin_mm": 13.0,
        "left_margin_mm": 7.0,
        "right_margin_mm": 7.0,
        "horizontal_gap_mm": 2.5,
        "vertical_gap_mm": 0.0,
    },
    "21 Labels": {
        "paper_size": "A4",
        "label_width_mm": 63.5,
        "label_height_mm": 38.1,
        "rows": 7,
        "columns": 3,
        "top_margin_mm": 15.0,
        "bottom_margin_mm": 15.0,
        "left_margin_mm": 7.0,
        "right_margin_mm": 7.0,
        "horizontal_gap_mm": 2.5,
        "vertical_gap_mm": 0.0,
    },
    "18 Labels": {
        "paper_size": "A4",
        "label_width_mm": 63.5,
        "label_height_mm": 46.6,
        "rows": 6,
        "columns": 3,
        "top_margin_mm": 15.0,
        "bottom_margin_mm": 15.0,
        "left_margin_mm": 7.0,
        "right_margin_mm": 7.0,
        "horizontal_gap_mm": 2.5,
        "vertical_gap_mm": 0.0,
    },
    "16 Labels": {
        "paper_size": "A4",
        "label_width_mm": 99.1,
        "label_height_mm": 33.9,
        "rows": 8,
        "columns": 2,
        "top_margin_mm": 13.0,
        "bottom_margin_mm": 13.0,
        "left_margin_mm": 4.5,
        "right_margin_mm": 4.5,
        "horizontal_gap_mm": 2.5,
        "vertical_gap_mm": 0.0,
    },
    "14 Labels": {
        "paper_size": "A4",
        "label_width_mm": 99.1,
        "label_height_mm": 38.1,
        "rows": 7,
        "columns": 2,
        "top_margin_mm": 15.0,
        "bottom_margin_mm": 15.0,
        "left_margin_mm": 4.5,
        "right_margin_mm": 4.5,
        "horizontal_gap_mm": 2.5,
        "vertical_gap_mm": 0.0,
    },
    "10 Labels": {
        "paper_size": "A4",
        "label_width_mm": 99.1,
        "label_height_mm": 57.0,
        "rows": 5,
        "columns": 2,
        "top_margin_mm": 22.0,
        "bottom_margin_mm": 22.0,
        "left_margin_mm": 4.5,
        "right_margin_mm": 4.5,
        "horizontal_gap_mm": 2.5,
        "vertical_gap_mm": 0.0,
    },
    "8 Labels": {
        "paper_size": "A4",
        "label_width_mm": 99.1,
        "label_height_mm": 67.7,
        "rows": 4,
        "columns": 2,
        "top_margin_mm": 13.0,
        "bottom_margin_mm": 13.0,
        "left_margin_mm": 4.5,
        "right_margin_mm": 4.5,
        "horizontal_gap_mm": 2.5,
        "vertical_gap_mm": 0.0,
    },
    "Custom": {},
}


def list_templates() -> list[str]:
    """Return all available template names (built-in + saved presets)."""
    names = list(BUILTIN_TEMPLATES.keys())
    if os.path.isdir(PRESETS_DIR):
        for fn in os.listdir(PRESETS_DIR):
            if fn.endswith(".json"):
                try:
                    with open(os.path.join(PRESETS_DIR, fn), encoding="utf-8") as f:
                        data = json.load(f)
                    name = data.get("name", fn[:-5])
                    if name not in names:
                        names.append(name)
                except Exception:
                    pass
    return names


def apply_template(settings: LabelSettings, name: str) -> LabelSettings:
    """Apply a named template to a LabelSettings, return updated copy."""
    data = settings.to_dict()

    if name in BUILTIN_TEMPLATES and BUILTIN_TEMPLATES[name]:
        data.update(BUILTIN_TEMPLATES[name])
        data["template_name"] = name
    else:
        # Try loading from presets dir
        preset = _load_preset_by_name(name)
        if preset:
            data.update(preset)
            data["template_name"] = name

    return LabelSettings.from_dict(data)


def save_custom_preset(settings: LabelSettings, name: str) -> str:
    """Save a custom preset JSON to presets dir. Returns saved path."""
    os.makedirs(PRESETS_DIR, exist_ok=True)
    safe_name = "".join(c if c.isalnum() or c in " _-" else "_" for c in name)
    path = os.path.join(PRESETS_DIR, f"{safe_name}.json")
    payload = {
        "name": name,
        "paper_size": settings.paper_size,
        "label_width_mm": settings.label_width_mm,
        "label_height_mm": settings.label_height_mm,
        "rows": settings.rows,
        "columns": settings.columns,
        "top_margin_mm": settings.top_margin_mm,
        "bottom_margin_mm": settings.bottom_margin_mm,
        "left_margin_mm": settings.left_margin_mm,
        "right_margin_mm": settings.right_margin_mm,
        "horizontal_gap_mm": settings.horizontal_gap_mm,
        "vertical_gap_mm": settings.vertical_gap_mm,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    return path


def _load_preset_by_name(name: str) -> Optional[dict]:
    if not os.path.isdir(PRESETS_DIR):
        return None
    for fn in os.listdir(PRESETS_DIR):
        if not fn.endswith(".json"):
            continue
        try:
            with open(os.path.join(PRESETS_DIR, fn), encoding="utf-8") as f:
                data = json.load(f)
            if data.get("name") == name:
                # Convert inch to mm if needed
                unit = data.get("unit", "mm")
                if unit == "inch":
                    factor = 25.4
                    for key in [
                        "label_width", "label_height",
                        "top_margin", "bottom_margin",
                        "left_margin", "right_margin",
                        "horizontal_gap", "vertical_gap",
                    ]:
                        if key in data:
                            data[f"{key}_mm"] = round(data[key] * factor, 4)
                return data
        except Exception:
            pass
    return None
