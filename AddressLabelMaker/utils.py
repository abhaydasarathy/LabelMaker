"""
utils.py
Shared utility functions for file I/O, color manipulation,
dialog helpers, and platform detection.
"""

from __future__ import annotations
import json
import os
import platform
import subprocess
import sys
import tempfile
from typing import Optional

import customtkinter as ctk


# ---------------------------------------------------------------------------
# Platform
# ---------------------------------------------------------------------------

def is_windows() -> bool:
    return platform.system() == "Windows"

def is_mac() -> bool:
    return platform.system() == "Darwin"


# ---------------------------------------------------------------------------
# File helpers
# ---------------------------------------------------------------------------

def resource_path(relative: str) -> str:
    """
    Resolve path to a bundled resource — works both in development
    and when packaged with PyInstaller (--onefile).
    """
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative)


def make_temp_pdf() -> str:
    """Create a temporary file path for preview PDFs."""
    fd, path = tempfile.mkstemp(suffix=".pdf", prefix="alm_preview_")
    os.close(fd)
    return path


def safe_remove(path: Optional[str]) -> None:
    """Remove a file if it exists, silently."""
    if path and os.path.isfile(path):
        try:
            os.remove(path)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Printing
# ---------------------------------------------------------------------------

def print_pdf(path: str) -> None:
    """Open the native print dialog for a PDF."""
    if not os.path.isfile(path):
        raise FileNotFoundError(f"PDF not found: {path}")

    if is_windows():
        os.startfile(path, "print")
    elif is_mac():
        subprocess.run(["lpr", path], check=True)
    else:
        # Linux: try lpr, else open with default viewer
        try:
            subprocess.run(["lpr", path], check=True)
        except FileNotFoundError:
            subprocess.run(["xdg-open", path])


def open_file(path: str) -> None:
    """Open a file with the system default application."""
    if is_windows():
        os.startfile(path)
    elif is_mac():
        subprocess.run(["open", path])
    else:
        subprocess.run(["xdg-open", path])


# ---------------------------------------------------------------------------
# Color utilities
# ---------------------------------------------------------------------------

def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """Convert '#RRGGBB' to (R, G, B) tuple."""
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))  # type: ignore


def rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{r:02X}{g:02X}{b:02X}"


def luminance(hex_color: str) -> float:
    """Relative luminance of a hex color (0=black, 1=white)."""
    r, g, b = hex_to_rgb(hex_color)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255.0


def contrast_text(bg_hex: str) -> str:
    """Return '#000000' or '#FFFFFF' for readable text on bg_hex."""
    return "#000000" if luminance(bg_hex) > 0.5 else "#FFFFFF"


# ---------------------------------------------------------------------------
# Project file (.alm)
# ---------------------------------------------------------------------------

def save_project(
    path: str,
    addresses_text: str,
    settings_dict: dict,
) -> None:
    """Save project state to a .alm (JSON) file."""
    payload = {
        "version": 1,
        "addresses": addresses_text,
        "settings": settings_dict,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def load_project(path: str) -> tuple[str, dict]:
    """Load project from a .alm file. Returns (addresses_text, settings_dict)."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("addresses", ""), data.get("settings", {})


# ---------------------------------------------------------------------------
# Dialog helpers (CTk-compatible)
# ---------------------------------------------------------------------------

def show_error(parent, title: str, message: str) -> None:
    """Show a modern error dialog."""
    dialog = ctk.CTkToplevel(parent)
    dialog.title(title)
    dialog.geometry("420x180")
    dialog.resizable(False, False)
    dialog.grab_set()
    dialog.lift()
    dialog.focus_force()

    ctk.CTkLabel(
        dialog,
        text=f"⚠  {title}",
        font=ctk.CTkFont(size=15, weight="bold"),
    ).pack(padx=24, pady=(20, 6))
    ctk.CTkLabel(
        dialog,
        text=message,
        wraplength=370,
        justify="center",
    ).pack(padx=24, pady=(0, 16))
    ctk.CTkButton(
        dialog,
        text="OK",
        width=90,
        command=dialog.destroy,
    ).pack(pady=(0, 20))


def show_info(parent, title: str, message: str) -> None:
    """Show a modern info dialog."""
    dialog = ctk.CTkToplevel(parent)
    dialog.title(title)
    dialog.geometry("420x180")
    dialog.resizable(False, False)
    dialog.grab_set()
    dialog.lift()
    dialog.focus_force()

    ctk.CTkLabel(
        dialog,
        text=f"✓  {title}",
        font=ctk.CTkFont(size=15, weight="bold"),
    ).pack(padx=24, pady=(20, 6))
    ctk.CTkLabel(
        dialog,
        text=message,
        wraplength=370,
        justify="center",
    ).pack(padx=24, pady=(0, 16))
    ctk.CTkButton(
        dialog,
        text="OK",
        width=90,
        command=dialog.destroy,
    ).pack(pady=(0, 20))


def ask_string(parent, title: str, prompt: str, initial: str = "") -> Optional[str]:
    """Simple string input dialog. Returns entered string or None if cancelled."""
    result: list[Optional[str]] = [None]

    dialog = ctk.CTkToplevel(parent)
    dialog.title(title)
    dialog.geometry("400x180")
    dialog.resizable(False, False)
    dialog.grab_set()
    dialog.lift()
    dialog.focus_force()

    ctk.CTkLabel(dialog, text=prompt).pack(padx=24, pady=(20, 6))
    entry = ctk.CTkEntry(dialog, width=300)
    entry.insert(0, initial)
    entry.pack(padx=24, pady=(0, 12))
    entry.focus()

    def on_ok():
        result[0] = entry.get()
        dialog.destroy()

    def on_cancel():
        dialog.destroy()

    btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
    btn_frame.pack()
    ctk.CTkButton(btn_frame, text="OK", width=80, command=on_ok).pack(side="left", padx=8)
    ctk.CTkButton(btn_frame, text="Cancel", width=80, command=on_cancel,
                  fg_color="gray40").pack(side="left", padx=8)

    dialog.bind("<Return>", lambda e: on_ok())
    dialog.bind("<Escape>", lambda e: on_cancel())
    dialog.wait_window()
    return result[0]
