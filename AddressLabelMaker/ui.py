"""
ui.py
Main application window built with CustomTkinter.
Three-panel layout: Input | Preview | Settings
"""

from __future__ import annotations
import os
import sys
import tempfile
import threading
import time
from tkinter import filedialog, colorchooser, font as tkfont
from typing import Optional

import customtkinter as ctk
from PIL import Image, ImageTk

from parser import Address, parse_text, parse_file
from pdf_generator import generate_pdf, generate_preview_pdf
from preview import PreviewRenderer, pdf_to_images
from settings import LabelSettings, ZOOM_LEVELS, FONT_SIZES, PAPER_SIZES
from templates import list_templates, apply_template, save_custom_preset
from utils import (
    make_temp_pdf, safe_remove, print_pdf, open_file,
    save_project, load_project, show_error, show_info, ask_string,
    resource_path,
)


# ---------------------------------------------------------------------------
# Drag-and-drop support (optional — graceful fallback)
# ---------------------------------------------------------------------------
try:
    from tkinterdnd2 import TkinterDnD, DND_FILES
    _DND_AVAILABLE = True
except ImportError:
    _DND_AVAILABLE = False
    TkinterDnD = None
    DND_FILES = None


# ---------------------------------------------------------------------------
# Preview canvas widget
# ---------------------------------------------------------------------------

class PreviewCanvas(ctk.CTkScrollableFrame):
    """Scrollable canvas that displays PDF page images."""

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self._image_labels: list[ctk.CTkLabel] = []
        self._tk_images: list[ImageTk.PhotoImage] = []

    def display_images(self, images: list[Image.Image]) -> None:
        """Replace preview with new page images."""
        # Clear existing
        for lbl in self._image_labels:
            lbl.destroy()
        self._image_labels.clear()
        self._tk_images.clear()

        if not images:
            placeholder = ctk.CTkLabel(
                self,
                text="No preview available.\nPaste addresses to begin.",
                font=ctk.CTkFont(size=13),
                text_color="gray60",
            )
            placeholder.pack(expand=True, pady=40)
            self._image_labels.append(placeholder)
            return

        for img in images:
            tk_img = ImageTk.PhotoImage(img)
            self._tk_images.append(tk_img)
            lbl = ctk.CTkLabel(self, image=tk_img, text="")
            lbl.pack(pady=8)
            self._image_labels.append(lbl)

    def show_loading(self) -> None:
        for lbl in self._image_labels:
            lbl.destroy()
        self._image_labels.clear()
        self._tk_images.clear()
        lbl = ctk.CTkLabel(
            self,
            text="⟳  Generating preview…",
            font=ctk.CTkFont(size=13),
            text_color="gray60",
        )
        lbl.pack(expand=True, pady=40)
        self._image_labels.append(lbl)


# ---------------------------------------------------------------------------
# Settings panel (right column)
# ---------------------------------------------------------------------------

class SettingsPanel(ctk.CTkScrollableFrame):
    """Right panel: template, layout, font, and appearance controls."""

    def __init__(self, master, app: "App", **kwargs):
        super().__init__(master, label_text="Settings", **kwargs)
        self._app = app
        self._building = False
        self._build()

    # ------------------------------------------------------------------
    def _build(self) -> None:
        self._building = True
        s = self._app.settings

        def section(text: str) -> None:
            ctk.CTkLabel(
                self,
                text=text,
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color="gray70",
            ).pack(anchor="w", padx=8, pady=(14, 2))

        def row_label(text: str) -> ctk.CTkLabel:
            return ctk.CTkLabel(self, text=text, anchor="w", width=120)

        def make_row(label: str) -> ctk.CTkFrame:
            f = ctk.CTkFrame(self, fg_color="transparent")
            f.pack(fill="x", padx=8, pady=2)
            row_label(label).pack(side="left")
            return f

        # ── Template ────────────────────────────────────────────────────
        section("Template")
        f = make_row("Preset")
        self._template_var = ctk.StringVar(value=s.template_name)
        self._template_menu = ctk.CTkOptionMenu(
            f, variable=self._template_var,
            values=list_templates(),
            width=160,
            command=self._on_template,
        )
        self._template_menu.pack(side="left", padx=4)

        ctk.CTkButton(
            self, text="Save as Preset", height=28,
            command=self._save_preset,
        ).pack(fill="x", padx=8, pady=2)

        # ── Paper ────────────────────────────────────────────────────────
        section("Paper")
        f = make_row("Size")
        self._paper_var = ctk.StringVar(value=s.paper_size)
        ctk.CTkOptionMenu(
            f, variable=self._paper_var,
            values=list(PAPER_SIZES.keys()),
            width=120,
            command=lambda v: self._update("paper_size", v),
        ).pack(side="left", padx=4)

        # ── Layout ───────────────────────────────────────────────────────
        section("Layout")

        self._rows_var = ctk.StringVar(value=str(s.rows))
        self._cols_var = ctk.StringVar(value=str(s.columns))

        f = make_row("Rows")
        ctk.CTkEntry(f, textvariable=self._rows_var, width=60).pack(side="left", padx=4)
        f.bind("<FocusOut>", lambda e: self._update_int("rows", self._rows_var))

        f = make_row("Columns")
        ctk.CTkEntry(f, textvariable=self._cols_var, width=60).pack(side="left", padx=4)

        self._lw_var = ctk.StringVar(value=str(s.label_width_mm))
        self._lh_var = ctk.StringVar(value=str(s.label_height_mm))

        f = make_row("Label W (mm)")
        ctk.CTkEntry(f, textvariable=self._lw_var, width=80).pack(side="left", padx=4)

        f = make_row("Label H (mm)")
        ctk.CTkEntry(f, textvariable=self._lh_var, width=80).pack(side="left", padx=4)

        # Margins
        section("Margins (mm)")
        margin_fields = [
            ("Top", "top_margin_mm"),
            ("Bottom", "bottom_margin_mm"),
            ("Left", "left_margin_mm"),
            ("Right", "right_margin_mm"),
            ("H Gap", "horizontal_gap_mm"),
            ("V Gap", "vertical_gap_mm"),
        ]
        self._margin_vars: dict[str, ctk.StringVar] = {}
        for label, attr in margin_fields:
            var = ctk.StringVar(value=str(getattr(s, attr)))
            self._margin_vars[attr] = var
            f = make_row(label)
            ctk.CTkEntry(f, textvariable=var, width=70).pack(side="left", padx=4)

        # ── Font ─────────────────────────────────────────────────────────
        section("Font")
        available_fonts = sorted({
            "Helvetica", "Times-Roman", "Courier",
        })
        self._font_var = ctk.StringVar(value=s.font_name)
        f = make_row("Font")
        ctk.CTkOptionMenu(
            f, variable=self._font_var,
            values=available_fonts,
            width=160,
            command=lambda v: self._update("font_name", v),
        ).pack(side="left", padx=4)

        self._bold_var = ctk.BooleanVar(value=s.font_bold)
        self._italic_var = ctk.BooleanVar(value=s.font_italic)

        style_row = ctk.CTkFrame(self, fg_color="transparent")
        style_row.pack(fill="x", padx=8, pady=2)
        ctk.CTkCheckBox(
            style_row, text="Bold", variable=self._bold_var,
            command=lambda: self._update("font_bold", self._bold_var.get()),
            width=70,
        ).pack(side="left", padx=4)
        ctk.CTkCheckBox(
            style_row, text="Italic", variable=self._italic_var,
            command=lambda: self._update("font_italic", self._italic_var.get()),
            width=70,
        ).pack(side="left", padx=4)

        self._fsize_var = ctk.StringVar(value=str(s.font_size))
        f = make_row("Size")
        ctk.CTkOptionMenu(
            f, variable=self._fsize_var,
            values=[str(x) for x in FONT_SIZES],
            width=80,
            command=lambda v: self._update("font_size", int(v)),
        ).pack(side="left", padx=4)

        # ── Label style ──────────────────────────────────────────────────
        section("Label Style")

        self._padding_var = ctk.StringVar(value=str(s.padding_mm))
        self._radius_var = ctk.StringVar(value=str(s.border_radius_mm))
        self._bwidth_var = ctk.StringVar(value=str(s.border_width))

        f = make_row("Padding (mm)")
        ctk.CTkEntry(f, textvariable=self._padding_var, width=70).pack(side="left", padx=4)
        f = make_row("Corner Radius")
        ctk.CTkEntry(f, textvariable=self._radius_var, width=70).pack(side="left", padx=4)
        f = make_row("Border Width")
        ctk.CTkEntry(f, textvariable=self._bwidth_var, width=70).pack(side="left", padx=4)

        # ── Colours ──────────────────────────────────────────────────────
        section("Colors")
        color_fields = [
            ("Border", "border_color"),
            ("Label BG", "label_color"),
            ("Text", "text_color"),
        ]
        self._color_buttons: dict[str, ctk.CTkButton] = {}
        for label, attr in color_fields:
            f = make_row(label)
            btn = ctk.CTkButton(
                f,
                text=getattr(s, attr),
                width=110,
                height=26,
                fg_color=getattr(s, attr),
                text_color="#000000" if _luminance(getattr(s, attr)) > 0.5 else "#FFFFFF",
                command=lambda a=attr: self._pick_color(a),
            )
            btn.pack(side="left", padx=4)
            self._color_buttons[attr] = btn

        # ── Appearance ───────────────────────────────────────────────────
        section("Appearance")
        self._theme_var = ctk.StringVar(value=s.theme)
        f = make_row("Theme")
        ctk.CTkOptionMenu(
            f, variable=self._theme_var,
            values=["Dark", "Light", "System"],
            width=110,
            command=self._on_theme,
        ).pack(side="left", padx=4)

        # ── Spacer + apply button ─────────────────────────────────────────
        ctk.CTkFrame(self, height=8, fg_color="transparent").pack()
        ctk.CTkButton(
            self, text="Apply All Settings", height=34,
            command=self._apply_all,
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(fill="x", padx=8, pady=4)

        self._building = False

    # ------------------------------------------------------------------
    # Change handlers
    # ------------------------------------------------------------------

    def _update(self, attr: str, value) -> None:
        if self._building:
            return
        setattr(self._app.settings, attr, value)
        self._app.schedule_preview()

    def _update_int(self, attr: str, var: ctk.StringVar) -> None:
        try:
            setattr(self._app.settings, attr, int(var.get()))
            self._app.schedule_preview()
        except ValueError:
            pass

    def _update_float(self, attr: str, var: ctk.StringVar) -> None:
        try:
            setattr(self._app.settings, attr, float(var.get()))
            self._app.schedule_preview()
        except ValueError:
            pass

    def _on_template(self, name: str) -> None:
        if self._building:
            return
        self._app.settings = apply_template(self._app.settings, name)
        self.refresh()
        self._app.schedule_preview()

    def _on_theme(self, theme: str) -> None:
        ctk.set_appearance_mode(theme)
        self._update("theme", theme)

    def _pick_color(self, attr: str) -> None:
        current = getattr(self._app.settings, attr)
        color = colorchooser.askcolor(color=current, title=f"Choose {attr}")
        if color and color[1]:
            hex_color = color[1].upper()
            setattr(self._app.settings, attr, hex_color)
            btn = self._color_buttons[attr]
            btn.configure(
                text=hex_color,
                fg_color=hex_color,
                text_color="#000000" if _luminance(hex_color) > 0.5 else "#FFFFFF",
            )
            self._app.schedule_preview()

    def _save_preset(self) -> None:
        name = ask_string(
            self._app.root,
            "Save Preset",
            "Enter preset name:",
            initial=self._app.settings.template_name,
        )
        if not name:
            return
        save_custom_preset(self._app.settings, name)
        # Refresh template menu
        self._template_menu.configure(values=list_templates())
        show_info(self._app.root, "Preset Saved", f"Saved as '{name}'")

    def _apply_all(self) -> None:
        """Read all entry fields and apply to settings."""
        s = self._app.settings
        try:
            s.rows = int(self._rows_var.get())
            s.columns = int(self._cols_var.get())
            s.label_width_mm = float(self._lw_var.get())
            s.label_height_mm = float(self._lh_var.get())
            for attr, var in self._margin_vars.items():
                setattr(s, attr, float(var.get()))
            s.padding_mm = float(self._padding_var.get())
            s.border_radius_mm = float(self._radius_var.get())
            s.border_width = float(self._bwidth_var.get())
        except ValueError as e:
            show_error(self._app.root, "Invalid Value", f"Please enter valid numbers.\n{e}")
            return
        self._app.schedule_preview()

    def refresh(self) -> None:
        """Re-sync all controls from current settings (after template change)."""
        s = self._app.settings
        self._building = True
        try:
            self._template_var.set(s.template_name)
            self._paper_var.set(s.paper_size)
            self._rows_var.set(str(s.rows))
            self._cols_var.set(str(s.columns))
            self._lw_var.set(str(round(s.label_width_mm, 3)))
            self._lh_var.set(str(round(s.label_height_mm, 3)))
            for attr, var in self._margin_vars.items():
                var.set(str(round(getattr(s, attr), 3)))
            self._fsize_var.set(str(s.font_size))
            self._bold_var.set(s.font_bold)
            self._italic_var.set(s.font_italic)
            self._padding_var.set(str(s.padding_mm))
            self._radius_var.set(str(s.border_radius_mm))
            self._bwidth_var.set(str(s.border_width))
            for attr, btn in self._color_buttons.items():
                c = getattr(s, attr)
                btn.configure(
                    text=c, fg_color=c,
                    text_color="#000000" if _luminance(c) > 0.5 else "#FFFFFF",
                )
        finally:
            self._building = False


# ---------------------------------------------------------------------------
# Main Application
# ---------------------------------------------------------------------------

class App:
    """
    Main application controller. Owns the root window, all panels,
    settings, and the address list.
    """

    def __init__(self) -> None:
        print("Init settings...", flush=True)
        self.settings = LabelSettings()
        self.addresses: list[Address] = []
        self._preview_tmp: Optional[str] = None
        self._preview_lock = threading.Lock()
        self._debounce_job: Optional[str] = None

        # Set theme before creating root
        print("Set theme...", flush=True)
        ctk.set_appearance_mode(self.settings.theme)
        ctk.set_default_color_theme("blue")

        # Root window
        print("Creating root window...", flush=True)
        if _DND_AVAILABLE:
            self.root = TkinterDnD.Tk()
        else:
            self.root = ctk.CTk()
            # Apply CTk styling to root if not using TkinterDnD
        print("Root window created.", flush=True)
        self.root.title("Address Label Maker")
        self.root.geometry("1500x900")
        self.root.minsize(1100, 700)

        # Try to set icon
        print("Setting icon...", flush=True)
        icon_path = resource_path(os.path.join("assets", "icon.ico"))
        if os.path.isfile(icon_path):
            try:
                self.root.iconbitmap(icon_path)
            except Exception:
                pass

        print("Building UI...", flush=True)
        self._build_ui()
        print("Binding shortcuts...", flush=True)
        self._bind_shortcuts()
        print("Initializing preview renderer...", flush=True)
        self._preview_renderer = PreviewRenderer(self.root, self._on_preview_ready)

        # Welcome preview
        self.root.after(200, self.schedule_preview)
        print("Init done.", flush=True)
    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        # ── Toolbar ──────────────────────────────────────────────────────
        print("UI: Frame top...", flush=True)
        toolbar = ctk.CTkFrame(self.root, height=48, corner_radius=0)
        toolbar.pack(fill="x", side="top")
        toolbar.pack_propagate(False)

        print("UI: Logo label...", flush=True)
        logo_lbl = ctk.CTkLabel(
            toolbar,
            text="  ✉  Address Label Maker",
            font=ctk.CTkFont(size=16, weight="bold"),
        )
        logo_lbl.pack(side="left", padx=16)

        # Toolbar actions
        print("UI: Buttons loop...", flush=True)
        tb_btns = [
            ("New", self._new_project),
            ("Open", self._open_project),
            ("Save", self._save_project),
        ]
        for label, cmd in tb_btns:
            ctk.CTkButton(
                toolbar, text=label, width=70, height=30, command=cmd,
            ).pack(side="left", padx=4, pady=8)

        print("UI: Separator...", flush=True)
        CTkSeparator(toolbar, orientation="vertical").pack(side="left", padx=8, fill="y", pady=8)

        print("UI: Export/Print...", flush=True)
        ctk.CTkButton(
            toolbar, text="⬇  Export PDF", width=110, height=30,
            command=self._export_pdf,
            font=ctk.CTkFont(weight="bold"),
        ).pack(side="left", padx=4, pady=8)

        ctk.CTkButton(
            toolbar, text="🖨  Print", width=80, height=30,
            command=self._print,
        ).pack(side="left", padx=4, pady=8)

        # ── Main body ────────────────────────────────────────────────────
        print("UI: Main body...", flush=True)
        body = ctk.CTkFrame(self.root, corner_radius=0, fg_color="transparent")
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=2, minsize=300)
        body.columnconfigure(1, weight=5)
        body.columnconfigure(2, weight=2, minsize=280)
        body.rowconfigure(0, weight=1)

        # ── Left: Input panel ─────────────────────────────────────────────
        print("UI: Left panel...", flush=True)
        left = ctk.CTkFrame(body, corner_radius=8)
        left.grid(row=0, column=0, sticky="nsew", padx=(8, 4), pady=8)
        left.rowconfigure(1, weight=1)
        left.columnconfigure(0, weight=1)

        ctk.CTkLabel(
            left,
            text="Paste Addresses",
            font=ctk.CTkFont(size=14, weight="bold"),
        ).grid(row=0, column=0, sticky="w", padx=12, pady=(10, 4))

        self._text_box = ctk.CTkTextbox(
            left,
            font=ctk.CTkFont(size=11, family="Courier"),
            wrap="word",
        )
        self._text_box.grid(row=1, column=0, sticky="nsew", padx=8, pady=4)
        self._text_box.bind("<KeyRelease>", self._on_text_change)

        # Enable drag and drop on textbox
        print("UI: Drag and drop...", flush=True)
        if _DND_AVAILABLE:
            self._text_box.drop_target_register(DND_FILES)
            self._text_box.dnd_bind("<<Drop>>", self._on_drop)

        # Import buttons
        print("UI: Import buttons...", flush=True)
        btn_frame = ctk.CTkFrame(left, fg_color="transparent")
        btn_frame.grid(row=2, column=0, sticky="ew", padx=8, pady=6)

        import_btns = [
            ("TXT", lambda: self._import_file("txt")),
            ("CSV", lambda: self._import_file("csv")),
            ("Excel", lambda: self._import_file("xlsx")),
            ("Clear", self._clear),
        ]
        for label, cmd in import_btns:
            ctk.CTkButton(
                btn_frame, text=label, width=60, height=30, command=cmd,
            ).pack(side="left", padx=3)

        # ── Center: Preview panel ─────────────────────────────────────────
        print("UI: Center panel...", flush=True)
        center = ctk.CTkFrame(body, corner_radius=8)
        center.grid(row=0, column=1, sticky="nsew", padx=4, pady=8)
        center.rowconfigure(1, weight=1)
        center.columnconfigure(0, weight=1)

        # Preview toolbar
        prev_toolbar = ctk.CTkFrame(center, fg_color="transparent", height=40)
        prev_toolbar.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 0))
        prev_toolbar.grid_propagate(False)

        ctk.CTkLabel(
            prev_toolbar,
            text="Live Preview",
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(side="left", padx=4)

        ctk.CTkLabel(prev_toolbar, text="Zoom:").pack(side="left", padx=(16, 2))
        self._zoom_var = ctk.StringVar(value="100%")
        ctk.CTkOptionMenu(
            prev_toolbar,
            variable=self._zoom_var,
            values=[f"{z}%" for z in ZOOM_LEVELS],
            width=80,
            command=self._on_zoom,
        ).pack(side="left", padx=2)

        self._preview_canvas = PreviewCanvas(center, fg_color="transparent")
        self._preview_canvas.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)

        # ── Right: Settings panel ─────────────────────────────────────────
        print("UI: Right settings panel...", flush=True)
        self._settings_panel = SettingsPanel(body, app=self, width=280)
        self._settings_panel.grid(row=0, column=2, sticky="nsew", padx=(4, 8), pady=8)

        # ── Action buttons below settings ─────────────────────────────────
        # (already in settings panel via "Apply All" — extra ones in toolbar)

        # ── Status bar ───────────────────────────────────────────────────
        self._status_bar = ctk.CTkFrame(self.root, height=30, corner_radius=0)
        self._status_bar.pack(fill="x", side="bottom")
        self._status_var = ctk.StringVar(value="Ready")
        ctk.CTkLabel(
            self._status_bar,
            textvariable=self._status_var,
            font=ctk.CTkFont(size=11),
            anchor="w",
        ).pack(side="left", padx=12)

    # ------------------------------------------------------------------
    # Keyboard shortcuts
    # ------------------------------------------------------------------

    def _bind_shortcuts(self) -> None:
        r = self.root
        r.bind("<Control-n>", lambda e: self._new_project())
        r.bind("<Control-o>", lambda e: self._open_project())
        r.bind("<Control-s>", lambda e: self._save_project())
        r.bind("<Control-S>", lambda e: self._export_pdf())
        r.bind("<Control-p>", lambda e: self._print())
        r.bind("<Control-equal>", lambda e: self._zoom_step(1))
        r.bind("<Control-minus>", lambda e: self._zoom_step(-1))
        r.bind("<Control-MouseWheel>", self._on_ctrl_scroll)

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def _on_text_change(self, event=None) -> None:
        self.schedule_preview()

    def _on_drop(self, event) -> None:
        """Handle file drop onto the text box."""
        path = event.data.strip().strip("{}")
        try:
            addresses = parse_file(path)
            self._load_addresses(addresses, path)
        except Exception as e:
            show_error(self.root, "Import Error", str(e))

    def _on_zoom(self, value: str) -> None:
        zoom = int(value.rstrip("%"))
        self.settings.zoom = zoom
        self.schedule_preview()

    def _on_ctrl_scroll(self, event) -> None:
        delta = 1 if event.delta > 0 else -1
        self._zoom_step(delta)

    def _zoom_step(self, direction: int) -> None:
        current = self.settings.zoom
        idx = ZOOM_LEVELS.index(current) if current in ZOOM_LEVELS else 2
        new_idx = max(0, min(len(ZOOM_LEVELS) - 1, idx + direction))
        new_zoom = ZOOM_LEVELS[new_idx]
        self.settings.zoom = new_zoom
        self._zoom_var.set(f"{new_zoom}%")
        self.schedule_preview()

    # ------------------------------------------------------------------
    # Address loading helpers
    # ------------------------------------------------------------------

    def _get_text_addresses(self) -> list[Address]:
        raw = self._text_box.get("1.0", "end").strip()
        if not raw:
            return []
        return parse_text(raw)

    def _load_addresses(self, addresses: list[Address], source: str = "") -> None:
        """Load address list from file import (replaces current text)."""
        self._text_box.delete("1.0", "end")
        lines = []
        for addr in addresses:
            lines.append("\n".join(addr.lines))
            lines.append("")  # blank separator
        self._text_box.insert("1.0", "\n".join(lines).strip())
        self.schedule_preview()

    # ------------------------------------------------------------------
    # Import / export actions
    # ------------------------------------------------------------------

    def _import_file(self, fmt: str) -> None:
        ftypes = {
            "txt": [("Text files", "*.txt"), ("All files", "*.*")],
            "csv": [("CSV files", "*.csv"), ("All files", "*.*")],
            "xlsx": [("Excel files", "*.xlsx *.xls"), ("All files", "*.*")],
        }
        path = filedialog.askopenfilename(
            title=f"Import {fmt.upper()}",
            filetypes=ftypes.get(fmt, [("All files", "*.*")]),
        )
        if not path:
            return
        try:
            addresses = parse_file(path)
            if not addresses:
                show_error(self.root, "Import Error", "No addresses found in file.")
                return
            self._load_addresses(addresses, path)
        except Exception as e:
            show_error(self.root, "Import Error", f"Could not read file:\n{e}")

    def _export_pdf(self) -> None:
        addresses = self._get_text_addresses()
        if not addresses:
            show_error(self.root, "No Addresses", "Please enter or import addresses first.")
            return

        path = filedialog.asksaveasfilename(
            title="Export PDF",
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")],
            initialfile="address_labels.pdf",
        )
        if not path:
            return

        def do_export():
            try:
                pages = generate_pdf(addresses, self.settings, path)
                self.root.after(0, lambda: show_info(
                    self.root, "Export Complete",
                    f"Saved {len(addresses)} labels across {pages} page(s).\n{path}"
                ))
                self.root.after(0, lambda: open_file(path))
            except Exception as e:
                self.root.after(0, lambda: show_error(
                    self.root, "Export Failed", str(e)
                ))

        self._update_status("Generating PDF…")
        threading.Thread(target=do_export, daemon=True).start()

    def _print(self) -> None:
        addresses = self._get_text_addresses()
        if not addresses:
            show_error(self.root, "No Addresses", "Please enter or import addresses first.")
            return

        tmp = make_temp_pdf()

        def do_print():
            try:
                generate_pdf(addresses, self.settings, tmp)
                self.root.after(0, lambda: _do_open_print(tmp))
            except Exception as e:
                self.root.after(0, lambda: show_error(self.root, "Print Error", str(e)))

        def _do_open_print(path):
            try:
                print_pdf(path)
            except Exception as e:
                show_error(self.root, "Print Error", str(e))

        threading.Thread(target=do_print, daemon=True).start()

    def _clear(self) -> None:
        self._text_box.delete("1.0", "end")
        self.addresses = []
        self._preview_canvas.display_images([])
        self._update_status("Cleared.")

    # ------------------------------------------------------------------
    # Project save/load
    # ------------------------------------------------------------------

    def _new_project(self) -> None:
        self._clear()
        self.settings = LabelSettings()
        self._settings_panel.refresh()
        self._update_status("New project.")

    def _save_project(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Save Project",
            defaultextension=".alm",
            filetypes=[("Address Label Maker project", "*.alm"), ("All files", "*.*")],
            initialfile="project.alm",
        )
        if not path:
            return
        try:
            text = self._text_box.get("1.0", "end").strip()
            save_project(path, text, self.settings.to_dict())
            show_info(self.root, "Saved", f"Project saved to:\n{path}")
        except Exception as e:
            show_error(self.root, "Save Error", str(e))

    def _open_project(self) -> None:
        path = filedialog.askopenfilename(
            title="Open Project",
            filetypes=[("Address Label Maker project", "*.alm"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            text, settings_dict = load_project(path)
            self.settings = LabelSettings.from_dict(settings_dict)
            self._text_box.delete("1.0", "end")
            self._text_box.insert("1.0", text)
            self._settings_panel.refresh()
            self.schedule_preview()
        except Exception as e:
            show_error(self.root, "Open Error", str(e))

    # ------------------------------------------------------------------
    # Preview
    # ------------------------------------------------------------------

    def schedule_preview(self) -> None:
        """Debounced preview trigger — safe to call on every keystroke."""
        if self._debounce_job:
            try:
                self.root.after_cancel(self._debounce_job)
            except Exception:
                pass
        self._debounce_job = self.root.after(450, self._trigger_preview)

    def _trigger_preview(self) -> None:
        self._debounce_job = None
        addresses = self._get_text_addresses()
        self.addresses = addresses

        n = len(addresses)
        lpp = self.settings.labels_per_page()
        pages = max(1, (n + lpp - 1) // lpp) if n > 0 else 0

        self._update_status(
            f"Addresses: {n}  │  Pages: {pages}  │  Labels/Page: {lpp}"
            f"  │  Template: {self.settings.template_name}"
            f"  │  Zoom: {self.settings.zoom}%"
        )

        if not addresses:
            self._preview_canvas.display_images([])
            return

        self._preview_canvas.show_loading()
        s = self.settings
        zoom = self.settings.zoom

        def render_fn() -> Optional[str]:
            tmp = make_temp_pdf()
            try:
                generate_preview_pdf(addresses, s, tmp, max_pages=4)
                return tmp
            except Exception as e:
                print(f"[Preview] generation error: {e}")
                safe_remove(tmp)
                return None

        self._preview_renderer.request_render(render_fn, zoom=zoom)

    def _on_preview_ready(self, images: list[Image.Image]) -> None:
        self._preview_canvas.display_images(images)

    # ------------------------------------------------------------------
    # Status
    # ------------------------------------------------------------------

    def _update_status(self, msg: str) -> None:
        self._status_var.set(f"  {msg}")

    # ------------------------------------------------------------------
    # Run
    # ------------------------------------------------------------------

    def run(self) -> None:
        self.root.mainloop()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _luminance(hex_color: str) -> float:
    try:
        h = hex_color.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return (0.299 * r + 0.587 * g + 0.114 * b) / 255
    except Exception:
        return 0.5


class CTkSeparator(ctk.CTkFrame):
    """Thin separator line widget."""
    def __init__(self, master, orientation="horizontal", **kwargs):
        if orientation == "vertical":
            kwargs.setdefault("width", 1)
        else:
            kwargs.setdefault("height", 1)
        kwargs.setdefault("fg_color", "gray40")
        super().__init__(master, **kwargs)
