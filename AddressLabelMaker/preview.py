"""
preview.py
Converts PDF pages to PIL images using PyMuPDF for live preview display.
"""

from __future__ import annotations
import os
import tempfile
import threading
from typing import Callable, Optional

import fitz  # PyMuPDF
from PIL import Image


DPI_BASE = 96  # Base DPI for preview rendering


def pdf_to_images(
    pdf_path: str,
    zoom: float = 1.0,
    max_pages: int = 10,
    bg_color: tuple[int, int, int] = (224, 224, 224),
) -> list[Image.Image]:
    """
    Render PDF pages to PIL Images.

    Args:
        pdf_path: Path to source PDF
        zoom: Scale factor (1.0 = 96 DPI, 2.0 = 192 DPI)
        max_pages: Maximum pages to render
        bg_color: RGB background color

    Returns:
        List of PIL Images, one per page
    """
    images: list[Image.Image] = []

    if not os.path.isfile(pdf_path):
        return images

    try:
        doc = fitz.open(pdf_path)
        mat = fitz.Matrix(zoom * (DPI_BASE / 72), zoom * (DPI_BASE / 72))

        for page_num in range(min(len(doc), max_pages)):
            page = doc[page_num]
            pix = page.get_pixmap(matrix=mat, alpha=False)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            images.append(img)

        doc.close()
    except Exception as e:
        print(f"[Preview] PDF render error: {e}")

    return images


class PreviewRenderer:
    """
    Manages async preview generation with debouncing.
    Calls on_complete(images) on the main thread via after().
    """

    DEBOUNCE_MS = 450

    def __init__(self, widget, on_complete: Callable[[list[Image.Image]], None]) -> None:
        self._widget = widget          # tkinter widget for .after()
        self._on_complete = on_complete
        self._lock = threading.Lock()
        self._pending_job = None
        self._thread: Optional[threading.Thread] = None
        self._cancel_event = threading.Event()
        self._tmp_pdf: Optional[str] = None

    def request_render(
        self,
        render_fn: Callable[[], Optional[str]],
        zoom: float = 1.0,
    ) -> None:
        """
        Schedule a debounced render. render_fn() should generate the preview PDF
        and return its path (or None on failure).
        """
        # Cancel any pending debounce
        if self._pending_job is not None:
            try:
                self._widget.after_cancel(self._pending_job)
            except Exception:
                pass
            self._pending_job = None

        self._pending_job = self._widget.after(
            self.DEBOUNCE_MS,
            lambda: self._start_thread(render_fn, zoom),
        )

    def _start_thread(self, render_fn: Callable, zoom: float) -> None:
        """Kick off background render thread."""
        # Signal previous thread to stop (best-effort)
        self._cancel_event.set()
        self._cancel_event = threading.Event()
        cancel = self._cancel_event

        def worker():
            try:
                pdf_path = render_fn()
                if cancel.is_set() or not pdf_path:
                    return
                images = pdf_to_images(pdf_path, zoom=zoom / 100.0)
                if cancel.is_set():
                    return
                self._widget.after(0, lambda: self._on_complete(images))
            except Exception as e:
                print(f"[PreviewRenderer] Error: {e}")

        t = threading.Thread(target=worker, daemon=True)
        t.start()

    def cancel(self) -> None:
        """Cancel any pending render."""
        self._cancel_event.set()
        if self._pending_job:
            try:
                self._widget.after_cancel(self._pending_job)
            except Exception:
                pass
            self._pending_job = None
